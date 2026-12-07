"""RAPTOR summary trees, one per persona. The persona's chunks are clustered by meaning
(k-means on their embeddings), each cluster is summarized, then the summaries are clustered and
summarized again, up to one root. Chat search finds the summaries like chunks, so a broad
question can match a summary of many sections; the persona draft uses them for sources too
long to fit.

A summary blends its sources, so a tree is only built from sources that everyone who may chat
with the persona can read: public documents for a public persona. Search checks it again for
each reader, in case access changed since the tree was built.

Trees are rebuilt in the background when a persona's sources, contributors or visibility change
and when one of its sources is reprocessed. A failed rebuild keeps the old tree.
"""

import asyncio
import logging
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import numpy as np
from fastapi import BackgroundTasks
from langchain_core.embeddings import Embeddings
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.models import (
    Chunk,
    Document,
    Persona,
    PersonaSource,
    PersonaSummary,
    Section,
    User,
)
from app.services import llm
from app.services.document_access import visible_to
from app.services.ingestion.embedder import azure_embeddings, embed_texts
from app.services.persona_access import readable_by_its_audience

LOG = logging.getLogger(__name__)
CLUSTER_SIZE = 5  # about this many chunks or summaries go into one summary

SUMMARIZE = """Summarize these passages from Langan employees' documents for colleagues who \
will search them. Keep the concrete facts, decisions with their reasons, lessons, and the names \
of projects and people. Use only what the passages say. Write one paragraph."""


@dataclass(frozen=True)
class Node:
    text: str
    vector: list[float] | np.ndarray  # a chunk's comes from the database as a numpy array
    documents: frozenset[int]


def kmeans(vectors: np.ndarray, k: int, rounds: int = 20) -> list[list[int]]:
    """Groups the rows into at most k clusters of similar direction (cosine). Returns each
    cluster's row numbers, closest to its center first. Starts from evenly spaced rows, so the
    same input always gives the same clusters. CPU-bound: run it in a thread (cluster())."""
    unit = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    centers = unit[np.linspace(0, len(unit) - 1, k).round().astype(int)]
    for _ in range(rounds):
        labels = (unit @ centers.T).argmax(axis=1)
        moved = np.array(
            [
                unit[labels == c].mean(axis=0) if (labels == c).any() else centers[c]
                for c in range(k)
            ]
        )
        moved /= np.linalg.norm(moved, axis=1, keepdims=True)
        if np.allclose(moved, centers):
            break
        centers = moved
    similarity = unit @ centers.T
    labels, closeness = similarity.argmax(axis=1), similarity.max(axis=1)
    clusters = []
    for c in range(k):
        rows = np.flatnonzero(labels == c)
        if len(rows):
            # the most typical passages first: they're the ones kept if the text is cut
            clusters.append(rows[np.argsort(-closeness[rows], kind="stable")].tolist())
    return clusters


def level_size(nodes: int, budget: int) -> int:
    """How many clusters one level gets: about one per CLUSTER_SIZE nodes, but never more than
    the budget leaves after keeping enough for the levels above to reach one root (each level
    above has about a fifth as many). Decided before clustering, so its cost grows only with
    the number of nodes, not with their square."""
    return min(math.ceil(nodes / CLUSTER_SIZE), max(1, budget - math.ceil(budget / CLUSTER_SIZE)))


def cluster(nodes: list[Node], k: int) -> list[list[int]]:
    return kmeans(np.array([n.vector for n in nodes]), k)


async def tree_documents(db: AsyncSession, persona: Persona, model: str) -> list[int]:
    """The persona's searchable sources that everyone who may chat with it can read."""
    query = (
        select(Document.id)
        .join(PersonaSource, PersonaSource.document_id == Document.id)
        .where(
            PersonaSource.persona_id == persona.id,
            Document.status == "indexed",
            Document.searchable,
            Document.embedding_model == model,
            await readable_by_its_audience(db, persona),
        )
    )
    return list(await db.scalars(query))


async def summarize_up(
    nodes: list[Node], settings: Settings, embeddings: Embeddings
) -> list[tuple[int, Node]]:
    """Clusters and summarizes the nodes, level by level, until one is left or the summary
    budget runs out. Returns (level, summary) for every summary written."""
    model = llm.chat_model(settings)
    tree: list[tuple[int, Node]] = []
    budget, level = settings.raptor_max_summaries, 0
    while len(nodes) > 1 and budget:
        level += 1
        # in a thread: the event loop keeps answering other requests while it runs
        groups = await asyncio.to_thread(cluster, nodes, level_size(len(nodes), budget))
        # a cluster of one passage needs no summary, it's searchable as it is
        groups = [g for g in groups if len(g) > 1]
        if not groups:
            break
        texts = []
        for group in groups:
            passages = "\n\n".join(nodes[i].text for i in group)[: settings.max_context_chars]
            reply = await model.ainvoke([("system", SUMMARIZE), ("human", passages)])
            texts.append(str(reply.content).strip())
        vectors = await asyncio.to_thread(embed_texts, embeddings, texts)
        nodes = [
            Node(text, vector, frozenset().union(*(nodes[i].documents for i in group)))
            for text, vector, group in zip(texts, vectors, groups, strict=True)
        ]
        tree += [(level, node) for node in nodes]
        budget -= len(groups)
    return tree


async def rebuild(
    persona_id: int,
    settings: Settings | None = None,
    sessions: async_sessionmaker[AsyncSession] | None = None,
    embeddings: Embeddings | None = None,
) -> int | None:
    """Builds the persona's tree again and replaces the old one. Runs in the background, so it
    never raises.

    Returns:
        How many summaries the tree has (0 for a persona too small for one), or None if
        nothing was saved: it failed, or a rebuild that started later already saved its tree.
        Either way the tree in place stays.
    """
    settings = settings or get_settings()
    sessions = sessions or get_sessionmaker()
    try:
        async with sessions() as db:
            persona = await db.get(Persona, persona_id)
            if persona is None:
                return 0
            # when this transaction started, before the sources below are read
            read_at = await db.scalar(select(func.now()))
            documents = await tree_documents(db, persona, settings.embed_model)
            rows = await db.execute(
                select(Chunk.content, Chunk.embedding, Section.document_id)
                .join(Section, Section.id == Chunk.section_id)
                .where(Section.document_id.in_(documents), Chunk.embedding.is_not(None))
                .order_by(Section.document_id, Section.ordinal, Chunk.ordinal)
            )
            nodes = [Node(text, vector, frozenset([doc])) for text, vector, doc in rows]
        tree = []
        if len(nodes) >= settings.raptor_min_chunks:
            tree = await summarize_up(nodes, settings, embeddings or azure_embeddings(settings))
        async with sessions.begin() as db:
            # one replace at a time per persona: a second rebuild waits here, then its delete
            # sees this tree, so two never both stay. and only the newest read wins: a rebuild
            # that read the sources before the tree in place did would drop newer material
            current = await db.scalar(
                select(Persona.tree_read_at).where(Persona.id == persona_id).with_for_update()
            )
            if current is not None and current >= read_at:
                return None
            await db.execute(
                update(Persona).where(Persona.id == persona_id).values(tree_read_at=read_at)
            )
            await db.execute(delete(PersonaSummary).where(PersonaSummary.persona_id == persona_id))
            db.add_all(
                PersonaSummary(
                    persona_id=persona_id,
                    level=level,
                    content=node.text,
                    document_ids=sorted(node.documents),
                    embedding=node.vector,
                    embedding_model=settings.embed_model,
                )
                for level, node in tree
            )
        return len(tree)
    except Exception as error:
        # only the type: the message could hold document text
        LOG.warning("RAPTOR tree for persona %s failed: %s", persona_id, type(error).__name__)
        return None


# queues rebuilds of these personas' trees to run after the response, one after another, so a
# request never waits for the model. routes get this through deps.RebuildTrees
def rebuild_later(
    background_tasks: BackgroundTasks,
    persona_ids: Iterable[int],
    settings: Settings,
    sessions: async_sessionmaker[AsyncSession],
    embeddings: Embeddings | None,
) -> None:
    for persona_id in dict.fromkeys(persona_ids):  # each once, in order
        background_tasks.add_task(rebuild, persona_id, settings, sessions, embeddings)


async def rebuild_for_document(
    document_id: int,
    settings: Settings | None = None,
    sessions: async_sessionmaker[AsyncSession] | None = None,
    embeddings: Embeddings | None = None,
) -> None:
    """Rebuilds the tree of every persona that has this document as a source. Never raises,
    like rebuild: the document itself is already saved."""
    sessions = sessions or get_sessionmaker()
    try:
        async with sessions() as db:
            personas = list(
                await db.scalars(
                    select(PersonaSource.persona_id).where(PersonaSource.document_id == document_id)
                )
            )
    except Exception as error:
        LOG.warning("RAPTOR trees for document %s failed: %s", document_id, type(error).__name__)
        return
    for persona_id in personas:
        await rebuild(persona_id, settings, sessions, embeddings)


async def rebuild_stale(
    settings: Settings | None = None,
    sessions: async_sessionmaker[AsyncSession] | None = None,
    embeddings: Embeddings | None = None,
    documents: Sequence[int] = (),
) -> int:
    """Rebuilds the trees of personas with none yet (or one from another embedding model), and
    of personas with any of these documents as a source. For the reindex command. Returns how
    many personas it rebuilt."""
    settings = settings or get_settings()
    sessions = sessions or get_sessionmaker()
    current = select(PersonaSummary.persona_id).where(
        PersonaSummary.embedding_model == settings.embed_model
    )
    redone = select(PersonaSource.persona_id).where(PersonaSource.document_id.in_(documents))
    async with sessions() as db:
        personas = list(
            await db.scalars(
                select(Persona.id)
                .where(or_(Persona.id.not_in(current), Persona.id.in_(redone)))
                .order_by(Persona.id)
            )
        )
    for persona_id in personas:
        await rebuild(persona_id, settings, sessions, embeddings)
    return len(personas)


def readable_summaries(user: User, persona_id: int, model: str):
    """Where-clause for the persona's summaries this user may see: every document a summary is
    built from must still be one of its sources, searchable, and readable by them."""
    allowed = (
        select(Document.id)
        .join(PersonaSource, PersonaSource.document_id == Document.id)
        .where(
            PersonaSource.persona_id == persona_id,
            Document.status == "indexed",
            Document.searchable,
            Document.embedding_model == model,
            visible_to(user),
        )
    )
    return (
        (PersonaSummary.persona_id == persona_id)
        & (PersonaSummary.embedding_model == model)
        & PersonaSummary.document_ids.contained_by(func.array(allowed.scalar_subquery()))
    )
