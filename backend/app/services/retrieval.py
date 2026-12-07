"""Hybrid search for chat: vector and keyword search over one persona's indexed chunks,
merged with reciprocal rank fusion, keeping the best chunk of each section. The model reads
whole sections, so a section is the "parent" of its chunks."""

from collections.abc import Awaitable, Callable, Hashable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from langchain_core.embeddings import Embeddings
from sqlalchemy import ColumnElement, Select, Text, and_, cast, func, select, text
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.models import (
    EMBEDDING_DIM,
    Chunk,
    Document,
    Employee,
    PersonaSource,
    PersonaSummary,
    Section,
    User,
)
from app.services.document_access import visible_to
from app.services.ingestion.embedder import EmbeddingError, azure_embeddings
from app.services.raptor import readable_summaries

CANDIDATES = 50  # chunks each search contributes before the lists are merged
RRF_K = 60  # standard fusion constant: a larger value narrows the gap between ranks


class SearchError(Exception):
    """Search could not run. The message is safe to show to users."""


@dataclass(frozen=True)
class Source:
    """One retrieved section, through its best-matching chunk."""

    rank: int
    score: float  # cosine similarity of the matching chunk, 1 - cosine distance
    document_id: int
    filename: str
    section: str
    text: str  # the whole section: what the model reads
    persona: str  # the employee the document belongs to
    blended: tuple[int, ...] = ()  # a summary's documents (raptor.py), empty for a section

    @property
    def document_ids(self) -> tuple[int, ...]:
        """Every document behind it: chat saves them all, so history can hide it once the
        user can't open one of them."""
        return self.blended or (self.document_id,)


# (user, question, employee id, persona_id=...) -> sources
Search = Callable[..., Awaitable[list[Source]]]


async def embed_question(embeddings: Embeddings, question: str) -> list[float]:
    """Embed the question the same way the chunks were embedded.

    Raises:
        SearchError: If the embedding service fails.
    """
    try:
        vector = await embeddings.aembed_query(question)
    except Exception as error:
        raise SearchError("Document search is unavailable, try again later") from error
    if len(vector) != EMBEDDING_DIM:
        raise SearchError("Document search is unavailable, try again later")
    return vector


Pair = tuple[Hashable, Hashable]  # (chunk, its section), or (summary, itself)


def fuse(vector_rows: list[Pair], keyword_rows: list[Pair]) -> list[Pair]:
    """Merge two rankings with reciprocal rank fusion.

    Args:
        vector_rows: (chunk id, section id) pairs, closest meaning first.
        keyword_rows: (chunk id, section id) pairs, most matching words first.

    Returns:
        Every chunk from either list as (chunk id, section id), highest fused score first.
        Each list adds 1 / (RRF_K + rank) for every chunk it contains.
    """
    scores: dict[Hashable, float] = {}
    for rows in (vector_rows, keyword_rows):
        for rank, (chunk_id, _) in enumerate(rows, 1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (RRF_K + rank)
    section_of = dict(vector_rows) | dict(keyword_rows)
    return sorted(section_of.items(), key=lambda item: scores[item[0]], reverse=True)


def best_per_section(ranked: list[Pair], top_k: int) -> list:
    """Return the chunk ids of the top_k best-ranked chunks, at most one per section."""
    seen, chosen = set(), []
    for chunk_id, section_id in ranked:
        if section_id not in seen:
            seen.add(section_id)
            chosen.append(chunk_id)
        if len(chosen) == top_k:
            break
    return chosen


# a document the search can use right now: indexed, searchable, and embedded with this model.
# persona "ready" counts use it too, so they agree with what a chat can really find
def searchable_document(model: str) -> ColumnElement[bool]:
    return and_(
        Document.status == "indexed", Document.searchable, Document.embedding_model == model
    )


def searchable_chunks(
    user: User, employee_id: int | None, model: str, persona_id: int | None = None
) -> Select:
    """(chunk id, section id) of the persona's chunks this user may read.

    Only indexed, searchable documents embedded with the configured model count.
    """
    query = (
        select(Chunk.id, Chunk.section_id)
        .join(Section, Section.id == Chunk.section_id)
        .join(Document, Document.id == Section.document_id)
        .where(
            Chunk.embedding.is_not(None),
            searchable_document(model),
            visible_to(user),
        )
    )
    # a persona only answers from its approved sources, never from everything. visible_to
    # above still applies, so a persona shared with you doesn't open its private documents
    if persona_id is not None:
        approved = select(PersonaSource.document_id).where(PersonaSource.persona_id == persona_id)
        query = query.where(Document.id.in_(approved))
    # no persona: every document the user may read, or one employee's
    elif employee_id is not None:
        query = query.where(Document.employee_id == employee_id)
    return query


async def search(
    db: AsyncSession,
    embeddings: Embeddings,
    settings: Settings,
    user: User,
    question: str,
    employee_id: int | None,
    persona_id: int | None = None,
) -> list[Source]:
    """Find the persona's sections that best answer the question, among ones the user may read.

    Returns:
        Up to settings.retrieval_top_k sources, best first. Empty if nothing matches.

    Raises:
        SearchError: If the question cannot be embedded.
    """
    vector = await embed_question(embeddings, question)
    candidates = searchable_chunks(user, employee_id, settings.embed_model, persona_id)
    distance = Chunk.embedding.cosine_distance(vector)
    # postgres would require every word to match (AND); OR finds chunks with any of them
    words = cast(
        func.replace(cast(func.plainto_tsquery("english", question), Text), "&", "|"), TSQUERY
    )
    # the vector index finds the nearest chunks first and filters after; without this, a
    # persona with few documents could get no results. only applies to this transaction
    await db.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
    # chunks are ("chunk", id), grouped by ("section", id). summaries are their own group
    nearest = [
        (d, ("chunk", c), ("section", s))
        for c, s, d in await db.execute(
            candidates.add_columns(distance).order_by(distance).limit(CANDIDATES)
        )
    ]
    if persona_id is not None:
        # the persona's RAPTOR summaries compete with its chunks on meaning (raptor.py)
        summary_distance = PersonaSummary.embedding.cosine_distance(vector)
        summaries = await db.execute(
            select(PersonaSummary.id, summary_distance)
            .where(readable_summaries(user, persona_id, settings.embed_model))
            .order_by(summary_distance)
            .limit(CANDIDATES)
        )
        nearest += [(d, ("summary", i), ("summary", i)) for i, d in summaries]
    vector_rows = [(key, group) for _, key, group in sorted(nearest)[:CANDIDATES]]
    keyword_rows = await db.execute(
        candidates.where(Chunk.tsv.bool_op("@@")(words))
        .order_by(func.ts_rank(Chunk.tsv, words).desc(), Chunk.id)
        .limit(CANDIDATES)
    )
    ranked = fuse(vector_rows, [(("chunk", c), ("section", s)) for c, s in keyword_rows])
    chosen = best_per_section(ranked, settings.retrieval_top_k)
    if not chosen:
        return []
    chunks = [i for kind, i in chosen if kind == "chunk"]
    rows = await db.execute(
        select(
            Chunk.id,
            1 - distance,
            Document.id,
            Document.filename,
            Section.heading,
            Section.content,
            Employee.full_name,
        )
        .join(Section, Section.id == Chunk.section_id)
        .join(Document, Document.id == Section.document_id)
        .join(Employee, Employee.id == Document.employee_id)
        .where(Chunk.id.in_(chunks))
    )
    found = {("chunk", row[0]): row[1:] for row in rows}
    found |= await summary_sources(db, [i for kind, i in chosen if kind == "summary"], vector)
    # one that can't be loaded after all is left out, never a 500 (get_search also reads one
    # snapshot, so this is only a safety net)
    loaded = [key for key in chosen if key in found]
    return [Source(rank, *found[key]) for rank, key in enumerate(loaded, 1)]


async def summary_sources(db: AsyncSession, ids: list[int], vector: list[float]) -> dict:
    """What a chosen summary shows as a source: it's cited by the documents it summarizes."""
    if not ids:
        return {}
    summaries = (
        await db.execute(
            select(
                PersonaSummary.id,
                1 - PersonaSummary.embedding.cosine_distance(vector),
                PersonaSummary.level,
                PersonaSummary.content,
                PersonaSummary.document_ids,
            ).where(PersonaSummary.id.in_(ids))
        )
    ).all()
    documents = {
        d: (filename, person)
        for d, filename, person in await db.execute(
            select(Document.id, Document.filename, Employee.full_name)
            .join(Employee, Employee.id == Document.employee_id)
            .where(Document.id.in_({d for row in summaries for d in row.document_ids}))
        )
    }
    found = {}
    for summary_id, score, level, content, document_ids in summaries:
        if not all(d in documents for d in document_ids):
            continue  # one of its documents is gone, so it's left out
        files = [documents[d][0] for d in document_ids]
        people = ", ".join(sorted({documents[d][1] for d in document_ids}))
        shown = ", ".join(files[:3]) + (f" and {len(files) - 3} more" if len(files) > 3 else "")
        found[("summary", summary_id)] = (
            score,
            document_ids[0],
            f"Summary: {shown}",
            f"Summary, level {level}",
            content,
            people,
            tuple(document_ids),
        )
    return found


def get_search(
    settings: Annotated[Settings, Depends(get_settings)],
    sessions: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
) -> Search | None:
    """The search the chat uses. Tests replace it; None switches document search off."""

    async def run(
        user: User, question: str, employee_id: int | None, persona_id: int | None = None
    ) -> list[Source]:
        try:
            embeddings = azure_embeddings(settings)
        except EmbeddingError as error:
            raise SearchError(str(error)) from error
        # its own session: the chat's may be mid-transaction or failed by the time it searches
        async with sessions.begin() as db:
            # one snapshot for all its queries: a RAPTOR rebuild or a reprocess replacing rows
            # between them can't make a chosen result vanish. it only reads, so it never
            # conflicts with them
            await db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            return await search(db, embeddings, settings, user, question, employee_id, persona_id)

    return run
