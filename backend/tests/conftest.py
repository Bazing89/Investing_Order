import asyncio
import json
import sys
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.routes import cloud_chat
from app.core.config import Settings, get_settings
from app.core.session import get_db, get_sessionmaker
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parent.parent

# tests get their own database next to the dev one (appdb -> appdb_test), so dev data is safe
DEV_URL = make_url(get_settings().sqlalchemy_url)
if DEV_URL.host not in {None, "localhost", "127.0.0.1", "::1"}:
    raise RuntimeError("Tests require a local PostgreSQL database")
TEST_URL = DEV_URL.set(database=f"{DEV_URL.database}_test")


def pytest_asyncio_loop_factories() -> dict[str, Callable[[], asyncio.AbstractEventLoop]]:
    # Psycopg async connections cannot use Windows' default proactor loop.
    if sys.platform == "win32":
        return {"selector": asyncio.SelectorEventLoop}
    return {"default": asyncio.new_event_loop}


# runs once per pytest run: rebuilds the test database with all migrations
@pytest.fixture(scope="session")
def test_database() -> Iterator[None]:
    # CREATE/DROP DATABASE can't run inside a transaction, hence AUTOCOMMIT
    admin = create_engine(DEV_URL.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_URL.database}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{TEST_URL.database}"'))
    admin.dispose()

    setup = create_engine(TEST_URL)
    try:
        with setup.begin() as conn:
            config = Config(str(BACKEND_DIR / "alembic.ini"))
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
    finally:
        setup.dispose()
    yield


@pytest.fixture(scope="session")
def test_database_url(test_database: None) -> str:
    return TEST_URL.render_as_string(hide_password=False)


# empties every table after each test so tests can't affect each other
@pytest.fixture
def clean_tables(test_database: None) -> Iterator[None]:
    yield
    cleanup = create_engine(TEST_URL)
    with cleanup.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE users, employees, workspace.documents, workspace.sections, "
                "workspace.chunks, access_log CASCADE"
            )
        )
    cleanup.dispose()


# runs one SQL statement against the test database, for seeding and checking rows
@pytest.fixture
def sql(test_database_url: str):
    engine = create_engine(test_database_url)

    def run(statement: str, **params):
        with engine.begin() as conn:
            return conn.execute(text(statement), params)

    yield run
    engine.dispose()


# swaps the real get_db for one that uses the test database
@pytest.fixture
def client(clean_tables: None) -> Iterator[TestClient]:
    engine = create_async_engine(TEST_URL, poolclass=NullPool)
    TestingSession = async_sessionmaker(engine, autoflush=False, expire_on_commit=False)

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    # chats are saved after the reply streams, from their own session
    app.dependency_overrides[get_sessionmaker] = lambda: TestingSession
    backend_options = {"loop_factory": asyncio.SelectorEventLoop} if sys.platform == "win32" else {}
    with TestClient(app, backend_options=backend_options) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# chat tests don't search documents unless they replace get_search themselves
@pytest.fixture(autouse=True)
def no_document_search() -> Iterator[None]:
    from app.services.retrieval import get_search

    app.dependency_overrides[get_search] = lambda: None
    yield
    app.dependency_overrides.pop(get_search, None)


# uploads start ingestion in the background, which would embed with the real Azure api.
# every test gets a fake model instead; tests can replace it to make embedding fail
@pytest.fixture(autouse=True)
def fake_upload_embeddings() -> Iterator[None]:
    from langchain_core.embeddings import DeterministicFakeEmbedding

    from app.api.deps import get_embeddings
    from app.models import EMBEDDING_DIM

    fake = DeterministicFakeEmbedding(size=EMBEDDING_DIM)
    app.dependency_overrides[get_embeddings] = lambda: fake
    yield
    app.dependency_overrides.pop(get_embeddings, None)


# persona chats plan their searches with the model first (persona_agent.py), which would call
# the real Azure api. every test gets a planner that plans nothing, so the chat searches the
# question itself like before; test_persona_agent.py scripts its own
@pytest.fixture(autouse=True)
def no_search_planning(monkeypatch) -> None:
    from langchain_core.messages import AIMessage

    from app.services import persona_agent

    class NoPlan:
        async def ainvoke(self, messages):
            return AIMessage(content="")

    monkeypatch.setattr(persona_agent, "planner", lambda settings: NoPlan())


# stands in for the model: the reply is this list of events, tests can change it before asking
@pytest.fixture
def reply(client: TestClient, test_database_url: str, monkeypatch) -> list[dict]:
    events = [
        {"type": "token", "content": "Because "},
        {"type": "token", "content": "clay."},
        {"type": "done"},
    ]
    # pointed at the test database, and the cutoff is pinned so a developer's own .env
    # can't change the results
    settings = Settings(
        database_url=test_database_url,
        chat_history_enabled=True,
        chat_history_messages=10,
        chat_idle_minutes=5,
        max_context_chars=100_000,
        similarity_cutoff=0.54,
    )
    app.dependency_overrides[get_settings] = lambda: settings

    async def fake_chat(body, settings):
        async def stream():
            for event in events:
                yield f"data: {json.dumps(event)}\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    monkeypatch.setattr(cloud_chat, "chat", fake_chat)
    return events
