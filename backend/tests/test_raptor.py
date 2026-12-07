"""RAPTOR summary trees per persona (app/services/raptor.py): building them, who they're built
for, and finding them in a persona chat. The chat model is scripted, embeddings are fake."""

import asyncio

import numpy as np
import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.messages import AIMessage
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.models import EMBEDDING_DIM, User
from app.services import llm, raptor, retrieval
from tests.test_chats import user_id
from tests.test_documents import login, storage_root, upload  # noqa: F401 (fixture)
from tests.test_persona_lifecycle import linked_profile
from tests.test_personas import add_doc, add_persona

FAKE = DeterministicFakeEmbedding(size=EMBEDDING_DIM)


class Summarizer:
    """Stands in for the chat model: numbers its summaries and keeps what it was sent."""

    def __init__(self) -> None:
        self.sent: list[str] = []
        self.broken = False

    async def ainvoke(self, messages):
        if self.broken:
            raise RuntimeError("model is down")
        self.sent.append(messages[-1][1])
        return AIMessage(content=f"Summary {len(self.sent)}")


@pytest.fixture
def model(monkeypatch) -> Summarizer:
    summarizer = Summarizer()
    monkeypatch.setattr(llm, "chat_model", lambda settings: summarizer)
    return summarizer


@pytest.fixture
def setup(clean_tables, test_database_url) -> tuple:
    """Settings and sessions for the test database."""
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    sessions = async_sessionmaker(engine, autoflush=False, expire_on_commit=False)
    return Settings(_env_file=None, database_url=test_database_url), sessions


def near(axis: int, step: int) -> list[float]:
    """A vector pointing mostly along one axis, so chunks near the same axis cluster together."""
    vector = np.zeros(EMBEDDING_DIM)
    vector[axis], vector[100 + step] = 1.0, 0.1
    return vector.tolist()


def chunks(sql, document: int, texts_axes: list[tuple[str, int]]) -> None:
    """One section with these chunks, each embedded near its axis."""
    section = sql(
        "INSERT INTO sections (document_id, ordinal, heading, content)"
        " VALUES (:d, 0, 'Notes', 'x') RETURNING id",
        d=document,
    ).scalar_one()
    for ordinal, (text, axis) in enumerate(texts_axes):
        sql(
            "INSERT INTO chunks (section_id, ordinal, context_header, content, embedding)"
            " VALUES (:s, :o, 'Notes', :t, CAST(:v AS vector))",
            s=section,
            o=ordinal,
            t=text,
            v=str(near(axis, ordinal)),
        )


def three_topics(n: int = 4) -> list[tuple[str, int]]:
    return [(f"{topic} note {i}", axis) for axis, topic in enumerate("ABC") for i in range(n)]


def tree(sql, persona: int) -> list[tuple]:
    return sql(
        "SELECT level, document_ids FROM persona_summaries WHERE persona_id = :p ORDER BY id",
        p=persona,
    ).all()


def public_persona(client, sql, texts_axes) -> tuple[int, int]:
    """A public persona with one public source of these chunks. Returns (persona, document)."""
    login(client, sql, "jane@example.com")
    employee = sql("INSERT INTO employees (full_name) VALUES ('Bob') RETURNING id").scalar_one()
    document = add_doc(sql, employee)
    chunks(sql, document, texts_axes)
    owner = user_id(sql, "jane@example.com")
    return add_persona(sql, "Geotech", owner, sources=[document]), document


def test_kmeans_puts_similar_vectors_together() -> None:
    vectors = np.array([near(axis, step) for axis in (0, 1, 0, 1) for step in (0,)])
    assert sorted(raptor.kmeans(vectors, 2)) == [[0, 2], [1, 3]]


@pytest.mark.asyncio
async def test_a_tree_summarizes_clusters_up_to_one_root(client, sql, setup, model) -> None:
    persona, document = public_persona(client, sql, three_topics())

    assert await raptor.rebuild(persona, *setup, FAKE) == 4
    # three clusters of four chunks, then one summary of those three
    assert tree(sql, persona) == [(1, [document])] * 3 + [(2, [document])]
    assert model.sent[0] == "\n\n".join(f"A note {i}" for i in range(4))
    assert model.sent[3] == "Summary 1\n\nSummary 2\n\nSummary 3"


@pytest.mark.asyncio
async def test_a_small_persona_gets_no_tree_and_no_model_calls(client, sql, setup, model) -> None:
    persona, _ = public_persona(client, sql, three_topics()[:5])
    assert await raptor.rebuild(persona, *setup, FAKE) == 0
    assert (tree(sql, persona), model.sent) == ([], [])


@pytest.mark.asyncio
async def test_the_summary_budget_caps_model_calls_and_keeps_a_root(
    client, sql, setup, model, monkeypatch
) -> None:
    persona, document = public_persona(client, sql, three_topics())
    settings, sessions = setup
    asked, clusters = [], raptor.kmeans

    def counted(vectors, k):
        asked.append(k)
        return clusters(vectors, k)

    monkeypatch.setattr(raptor, "kmeans", counted)
    capped = settings.model_copy(update={"raptor_max_summaries": 3})

    assert await raptor.rebuild(persona, capped, sessions, FAKE) == 3
    assert len(model.sent) == 3
    # three topics would be three clusters, but the budget only leaves two, and one for a root
    assert asked == [2, 1]
    assert tree(sql, persona) == [(1, [document])] * 2 + [(2, [document])]


def test_kmeans_puts_the_most_central_passage_first() -> None:
    off, centre, near_it = near(0, 0), np.eye(EMBEDDING_DIM)[0], near(0, 1)
    off[100] = 1.0  # as far from the others as it still clusters with them
    # if a cluster's text is too long, the end is cut, so the outlier goes last
    assert raptor.kmeans(np.array([off, centre, near_it]), 1) == [[1, 2, 0]]


@pytest.mark.asyncio
async def test_clustering_runs_off_the_event_loop(client, sql, setup, model, monkeypatch) -> None:
    persona, _ = public_persona(client, sql, three_topics())
    loop, clusters = [], raptor.kmeans

    def watched(vectors, k):
        try:
            asyncio.get_running_loop()
            loop.append("on the event loop")
        except RuntimeError:
            loop.append("in a thread")
        return clusters(vectors, k)

    monkeypatch.setattr(raptor, "kmeans", watched)
    assert await raptor.rebuild(persona, *setup, FAKE) == 4
    # other requests on the worker keep being answered while it clusters
    assert set(loop) == {"in a thread"}


@pytest.mark.asyncio
async def test_a_failed_rebuild_keeps_the_old_tree(client, sql, setup, model) -> None:
    persona, _ = public_persona(client, sql, three_topics())
    await raptor.rebuild(persona, *setup, FAKE)
    model.broken = True

    assert await raptor.rebuild(persona, *setup, FAKE) is None
    assert len(tree(sql, persona)) == 4


@pytest.mark.asyncio
async def test_rebuilds_at_the_same_time_leave_one_tree(client, sql, setup, model) -> None:
    persona, _ = public_persona(client, sql, three_topics())
    # two quick edits, or two uploads, each start a rebuild
    first, second = raptor.rebuild(persona, *setup, FAKE), raptor.rebuild(persona, *setup, FAKE)
    # if the one that read first saves last, it's skipped (None): the other's tree is newer
    assert 4 in await asyncio.gather(first, second)
    assert len(tree(sql, persona)) == 4


@pytest.mark.asyncio
async def test_an_older_rebuild_never_replaces_a_newer_tree(client, sql, setup, model) -> None:
    persona, _ = public_persona(client, sql, three_topics())
    # the first rebuild reads the sources, then waits in its first model call
    waiting, release, summarize = asyncio.Event(), asyncio.Event(), model.ainvoke

    async def slow_first(messages):
        if not waiting.is_set():
            waiting.set()
            await release.wait()
        return await summarize(messages)

    model.ainvoke = slow_first
    older = asyncio.create_task(raptor.rebuild(persona, *setup, FAKE))
    await waiting.wait()
    # meanwhile a source is added, and its rebuild reads it and saves first
    added = add_doc(sql, sql("SELECT id FROM employees").scalar_one())
    chunks(sql, added, [(f"D note {i}", 3) for i in range(4)])
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=added)
    assert await raptor.rebuild(persona, *setup, FAKE)  # saved a tree

    release.set()
    assert await older is None  # it read the sources before the tree in place did
    assert added in {d for _, ids in tree(sql, persona) for d in ids}


@pytest.mark.asyncio
async def test_a_public_persona_is_built_only_from_public_sources(
    client, sql, setup, model
) -> None:
    persona, public = public_persona(client, sql, three_topics())
    employee = sql("INSERT INTO employees (full_name) VALUES ('Sam') RETURNING id").scalar_one()
    private = add_doc(sql, employee, confidentiality="private")
    chunks(sql, private, three_topics())
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=private)

    await raptor.rebuild(persona, *setup, FAKE)
    assert {d for _, ids in tree(sql, persona) for d in ids} == {public}


@pytest.mark.asyncio
async def test_a_private_persona_is_built_from_what_all_its_people_can_read(
    client, sql, setup, model
) -> None:
    login(client, sql, "jane@example.com")
    login(client, sql, "bob@example.com")
    bob = linked_profile(sql, "bob@example.com", "Bob")
    sam = sql("INSERT INTO employees (full_name) VALUES ('Sam') RETURNING id").scalar_one()
    # bob reads his own private file and jane uploaded it; nobody here reads sam's
    shared = add_doc(sql, bob, confidentiality="private")
    sql(
        "UPDATE documents SET uploaded_by = :u WHERE id = :d",
        u=user_id(sql, "jane@example.com"),
        d=shared,
    )
    hidden = add_doc(sql, sam, confidentiality="private")
    for document in (shared, hidden):
        chunks(sql, document, three_topics())
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(
        sql, "Bob", owner, visibility="private", contributors=[bob], sources=[shared, hidden]
    )

    await raptor.rebuild(persona, *setup, FAKE)
    assert {d for _, ids in tree(sql, persona) for d in ids} == {shared}


@pytest.mark.asyncio
async def test_persona_search_finds_summaries_only_their_readers_can_see(
    client, sql, setup, test_database_url
) -> None:
    persona, public = public_persona(client, sql, [("Soft clay note", 0)])
    employee = sql("INSERT INTO employees (full_name) VALUES ('Sam') RETURNING id").scalar_one()
    private = add_doc(sql, employee, confidentiality="private")
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=private)
    question = "How does the team handle soft clay?"
    vector = str([float(x) for x in FAKE.embed_query(question)])
    for document_ids, text in (([public], "Clay summary"), ([public, private], "Mixed summary")):
        sql(
            "INSERT INTO persona_summaries"
            " (persona_id, level, content, document_ids, embedding, embedding_model)"
            " VALUES (:p, 1, :t, :d, CAST(:v AS vector), :m)",
            p=persona,
            t=text,
            d=document_ids,
            v=vector,
            m=setup[0].embed_model,
        )

    settings, sessions = setup
    async with sessions.begin() as db:
        jane = await db.get(User, user_id(sql, "jane@example.com"))
        found = await retrieval.search(db, FAKE, settings, jane, question, None, persona)
    # the chunk ranks above it: it also matches the question's words, summaries only by meaning
    assert found[0].text == "x"
    summary = found[1]
    assert (summary.filename, summary.section, summary.text) == (
        "Summary: notes.md",
        "Summary, level 1",
        "Clay summary",
    )
    assert summary.document_id == public and summary.score == pytest.approx(1.0)
    # jane can't read the private source, so the summary that blends it is never shown
    assert "Mixed summary" not in [s.text for s in found]


def a_summary(sql, persona: int, document: int, model: str, question: str) -> None:
    """A level 1 summary of this document, as close to the question as can be."""
    sql(
        "INSERT INTO persona_summaries"
        " (persona_id, level, content, document_ids, embedding, embedding_model)"
        " VALUES (:p, 1, 'Clay summary', :d, CAST(:v AS vector), :m)",
        p=persona,
        d=[document],
        v=str([float(x) for x in FAKE.embed_query(question)]),
        m=model,
    )


@pytest.mark.asyncio
async def test_a_rebuild_during_a_chat_search_never_breaks_it(
    client, sql, setup, monkeypatch
) -> None:
    persona, document = public_persona(client, sql, [("Soft clay note", 0)])
    question = "How does the team handle soft clay?"
    settings, sessions = setup
    a_summary(sql, persona, document, settings.embed_model, question)
    monkeypatch.setattr(retrieval, "azure_embeddings", lambda settings: FAKE)
    load = retrieval.summary_sources

    async def rebuilt_meanwhile(db, ids, vector):
        # a rebuild replaces the tree after the search chose a summary, before it's read
        sql("DELETE FROM persona_summaries")
        return await load(db, ids, vector)

    monkeypatch.setattr(retrieval, "summary_sources", rebuilt_meanwhile)
    async with sessions() as db:
        jane = await db.get(User, user_id(sql, "jane@example.com"))
    found = await retrieval.get_search(settings, sessions)(jane, question, None, persona)
    # the search reads one snapshot, so the summary it chose is still there to show
    assert [s.text for s in found] == ["x", "Clay summary"]


@pytest.mark.asyncio
async def test_a_result_that_cant_be_loaded_is_left_out(client, sql, setup, monkeypatch) -> None:
    persona, document = public_persona(client, sql, [("Soft clay note", 0)])
    question = "How does the team handle soft clay?"
    settings, sessions = setup
    a_summary(sql, persona, document, settings.embed_model, question)

    async def gone(db, ids, vector):
        return {}

    monkeypatch.setattr(retrieval, "summary_sources", gone)
    async with sessions.begin() as db:
        jane = await db.get(User, user_id(sql, "jane@example.com"))
        found = await retrieval.search(db, FAKE, settings, jane, question, None, persona)
    assert [(s.rank, s.text) for s in found] == [(1, "x")]


def test_editing_a_personas_sources_rebuilds_its_tree(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    employee = sql("INSERT INTO employees (full_name) VALUES ('Bob') RETURNING id").scalar_one()
    document = add_doc(sql, employee)
    chunks(sql, document, three_topics())
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(sql, "Geotech", owner)
    assert tree(sql, persona) == []

    response = client.patch(
        f"/api/personas/{persona}", headers=jane, json={"source_ids": [document]}
    )
    assert response.status_code == 200
    # the rebuild ran after the response, in the background
    assert len(tree(sql, persona)) == 4
    # a rename doesn't change what it's built from, so no rebuild
    sent = len(model.sent)
    client.patch(f"/api/personas/{persona}", headers=jane, json={"name": "Geo"})
    assert len(model.sent) == sent


@pytest.mark.asyncio
async def test_backfill_builds_missing_trees_and_ones_of_redone_sources(
    client, sql, setup, model
) -> None:
    persona, document = public_persona(client, sql, three_topics())
    assert await raptor.rebuild_stale(*setup, FAKE) == 1
    assert await raptor.rebuild_stale(*setup, FAKE) == 0  # it has a current tree now
    assert await raptor.rebuild_stale(*setup, FAKE, documents=[document]) == 1


def recorded(monkeypatch, name: str) -> list:
    """Replaces raptor.<name> with a stand-in that records what it was called with."""
    calls = []

    async def record(target, *args):
        calls.append(target)

    monkeypatch.setattr(raptor, name, record)
    return calls


def test_deleting_a_source_removes_its_summaries_and_rebuilds_the_tree(
    client,
    sql,
    storage_root,  # noqa: F811
    monkeypatch,
) -> None:
    rebuilt = recorded(monkeypatch, "rebuild")
    jane = login(client, sql, "jane@example.com")
    profile = linked_profile(sql, "jane@example.com", "Jane")
    kept, deleted = add_doc(sql, profile), add_doc(sql, profile)
    sql("UPDATE documents SET uploaded_by = :u", u=user_id(sql, "jane@example.com"))
    persona = add_persona(sql, "Geotech", user_id(sql, "jane@example.com"), sources=[kept, deleted])
    for document_ids in ([kept], [kept, deleted], [deleted]):
        sql(
            "INSERT INTO persona_summaries"
            " (persona_id, level, content, document_ids, embedding, embedding_model)"
            " VALUES (:p, 1, 'x', :d, array_fill(0.1, ARRAY[1536])::vector, 'm')",
            p=persona,
            d=document_ids,
        )

    assert client.delete(f"/api/documents/{deleted}", headers=jane).status_code == 204
    # nothing made from it is left, and its persona's tree is built again after the response
    assert sql("SELECT document_ids FROM persona_summaries").scalars().all() == [[kept]]
    assert rebuilt == [persona]


def test_an_indexed_upload_rebuilds_the_trees_it_is_in(
    client,
    sql,
    storage_root,  # noqa: F811
    monkeypatch,
) -> None:
    rebuilt = recorded(monkeypatch, "rebuild_for_document")
    jane = login(client, sql, "jane@example.com")
    notes = ("notes.md", b"# Notes\n\n## Piles\n\nLoad test first.", "text/markdown")
    document = upload(client, jane, notes).json()[0]["id"]
    # after the pipeline saved it, from the upload's background task (not the pipeline)
    assert rebuilt == [document]
