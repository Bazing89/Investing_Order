import uuid
from collections.abc import Callable
from pathlib import Path

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.services.retrieval as retrieval
from app.core.config import Settings
from app.main import app
from app.models import EMBEDDING_DIM, User
from app.services.ingestion.pipeline import ingest_document
from app.services.retrieval import Source, get_search, search
from tests.test_chats import add_document, add_employee, ask, user_id
from tests.test_documents import login

FAKE = DeterministicFakeEmbedding(size=EMBEDDING_DIM)
# not saved, and on no one's profile: sees public documents only
READER = User(user_id=uuid.uuid4(), role="user")
REVIEW = "# Bid Review\n\n## Risks\n\nSoft clay by the river.\n\n## Decision\n\nNo-go on the bid."


@pytest.fixture
def find(clean_tables: None, sql, test_database_url: str, tmp_path: Path) -> Callable:
    """Adds documents through the real pipeline (fake embeddings) and searches them."""
    sessions = async_sessionmaker(
        create_async_engine(test_database_url, poolclass=NullPool), expire_on_commit=False
    )
    settings = Settings(_env_file=None, database_url=test_database_url, storage_root=str(tmp_path))
    (tmp_path / "uploads").mkdir()

    async def add(employee: int, filename: str, text: str, confidentiality: str = "public") -> int:
        raw_path = f"uploads/{uuid.uuid4().hex}.md"
        (tmp_path / raw_path).write_text(text, encoding="utf-8")
        doc = sql(
            "INSERT INTO documents (employee_id, filename, title, raw_path, confidentiality)"
            " VALUES (:e, :f, :f, :r, :c) RETURNING id",
            e=employee,
            f=filename,
            r=raw_path,
            c=confidentiality,
        ).scalar_one()
        result = await ingest_document(doc, settings=settings, sessions=sessions, embeddings=FAKE)
        assert result == "indexed"
        return doc

    async def run(
        question: str, employee: int | None, user: User = READER, persona: int | None = None
    ) -> list[Source]:
        async with sessions.begin() as db:
            return await search(db, FAKE, settings, user, question, employee, persona)

    run.add, run.settings, run.sessions = add, settings, sessions
    return run


@pytest.mark.asyncio
async def test_a_newly_ingested_document_is_found(find, sql) -> None:
    bob = add_employee(sql, "Bob Reynolds")
    await find.add(bob, "review.md", REVIEW)

    sources = await find("Was the clay a risk?", bob)

    # with fake vectors only the keyword "clay" makes Risks the best match
    assert (sources[0].filename, sources[0].section) == ("review.md", "Risks")
    assert sources[0].persona == "Bob Reynolds"
    assert "Soft clay" in sources[0].text
    assert [s.rank for s in sources] == [1, 2]


@pytest.mark.asyncio
async def test_only_the_personas_documents_the_user_may_read_are_searched(find, sql) -> None:
    bob, ana = add_employee(sql, "Bob Reynolds"), add_employee(sql, "Ana Ortiz")
    await find.add(bob, "public.md", "# Notes\n\nClay under the site.")
    await find.add(bob, "private.md", "# Notes\n\nClay under the site.", "private")
    await find.add(ana, "ana.md", "# Notes\n\nClay under the site.")
    admin = User(user_id=uuid.uuid4(), role="admin")

    assert {s.filename for s in await find("clay", bob)} == {"public.md"}
    assert {s.filename for s in await find("clay", bob, admin)} == {"public.md", "private.md"}
    # no persona: every document the user may read
    assert {s.filename for s in await find("clay", None)} == {"public.md", "ana.md"}


@pytest.mark.asyncio
async def test_a_persona_only_searches_its_approved_sources(find, sql) -> None:
    bob, ana = add_employee(sql, "Bob Reynolds"), add_employee(sql, "Ana Ortiz")
    notes = "# Notes\n\nClay under the site."
    approved = await find.add(bob, "approved.md", notes)
    await find.add(bob, "other.md", notes)
    private = await find.add(ana, "private.md", notes, "private")
    persona = sql("INSERT INTO personas (name) VALUES ('Team') RETURNING id").scalar_one()
    for doc in (approved, private):
        sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=doc)
    empty = sql("INSERT INTO personas (name) VALUES ('Empty') RETURNING id").scalar_one()

    # approved sources only, and the private one stays private
    assert {s.filename for s in await find("clay", bob, persona=persona)} == {"approved.md"}
    # the persona wins over employee_id: naming someone else changes nothing
    for employee in (ana, None, 10**12):
        assert {s.filename for s in await find("clay", employee, persona=persona)} == {
            "approved.md"
        }
    # no sources: no answer, never a fall back to everything
    assert await find("clay", None, persona=empty) == []


def test_chat_searches_the_chosen_persona(client, reply, sql) -> None:
    headers = login(client, sql, "reader@example.com")
    bob = add_employee(sql, "Bob Reynolds")
    doc = add_document(sql, bob, user_id(sql, "reader@example.com"))
    asked = []

    async def fake_search(user: User, question: str, employee_id, persona_id=None):
        asked.append(employee_id)
        return [Source(1, 0.9, doc, "a.md", "Risks", "Soft clay.", "Bob Reynolds")]

    app.dependency_overrides[get_search] = lambda: fake_search

    response = ask(client, headers, "Why?", employee_id=bob)
    assert response.status_code == 200
    assert '"filename": "a.md"' in response.text
    assert ask(client, headers, "Why?").status_code == 200  # no persona yet: still searches
    assert asked == [bob, None]


@pytest.mark.asyncio
async def test_the_chat_search_passes_the_persona_on(find, sql, monkeypatch) -> None:
    bob = add_employee(sql, "Bob Reynolds")
    notes = "# Notes\n\nClay under the site."
    approved = await find.add(bob, "approved.md", notes)
    await find.add(bob, "other.md", notes)
    persona = sql("INSERT INTO personas (name) VALUES ('Team') RETURNING id").scalar_one()
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=approved)
    # the real search the chat route gets, with fake embeddings instead of the azure api
    monkeypatch.setattr(retrieval, "azure_embeddings", lambda settings: FAKE)
    run = get_search(find.settings, find.sessions)

    found = await run(READER, "clay", None, persona_id=persona)
    assert {s.filename for s in found} == {"approved.md"}
