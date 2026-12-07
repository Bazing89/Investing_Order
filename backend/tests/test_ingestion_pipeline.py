import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding, Embeddings
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.models import EMBEDDING_DIM
from app.services.ingestion.employee import EmployeeInfo, from_profile, is_profile, merge_name
from app.services.ingestion.pipeline import PIPELINE_VERSION, ingest_document
from app.services.ingestion.reindex import reindex

FIXTURES = Path(__file__).parent / "fixtures" / "ingestion"
FAKE = DeterministicFakeEmbedding(size=EMBEDDING_DIM)
pytestmark = pytest.mark.asyncio
REVIEW = b"# Bid Review\n\n## Risks\n\nSoft clay by the river.\n\n## Decision\n\nNo-go on the bid."


class Broken(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("service down")

    def embed_query(self, text: str) -> list[float]:
        raise RuntimeError("service down")


@pytest.fixture
def pipeline(clean_tables: None, test_database_url: str, tmp_path: Path) -> tuple:
    """Settings and sessions for the test database, with uploads in tmp_path."""
    # NullPool: no connections are kept between tests, so there's nothing to close after
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    sessions = async_sessionmaker(engine, autoflush=False, expire_on_commit=False)
    settings = Settings(_env_file=None, database_url=test_database_url, storage_root=str(tmp_path))
    return settings, sessions


@pytest.fixture
def ingest(pipeline: tuple) -> Callable:
    """Runs the pipeline on the test database with fake embeddings."""
    settings, sessions = pipeline

    async def run(document_id: int, embeddings: Embeddings = FAKE) -> str:
        return await ingest_document(
            document_id, settings=settings, sessions=sessions, embeddings=embeddings
        )

    return run


@pytest.fixture
def upload(sql, tmp_path: Path) -> Callable[[str, bytes], int]:
    """Stores a file and its documents row the way the upload route does; returns the id."""

    def store(filename: str, content: bytes) -> int:
        raw_path = f"uploads/stored{Path(filename).suffix}"
        (tmp_path / "uploads").mkdir(exist_ok=True)
        (tmp_path / raw_path).write_bytes(content)
        employee = sql("INSERT INTO employees (full_name) VALUES ('Bob Reynolds') RETURNING id")
        return sql(
            "INSERT INTO documents (employee_id, filename, title, raw_path) "
            "VALUES (:e, :f, :f, :r) RETURNING id",
            e=employee.scalar_one(),
            f=filename,
            r=raw_path,
        ).scalar_one()

    return store


def chunks_of(sql, document_id: int) -> list[tuple]:
    return sql(
        "SELECT s.ordinal, s.heading, s.page_start, s.content, c.ordinal, c.page_start,"
        " c.context_header, c.content, vector_dims(c.embedding) FROM chunks c"
        " JOIN sections s ON s.id = c.section_id WHERE s.document_id = :d"
        " ORDER BY s.ordinal, c.ordinal",
        d=document_id,
    ).all()


def jobs_of(sql, document_id: int) -> list[tuple]:
    return sql(
        "SELECT status, attempt FROM ingestion_jobs WHERE document_id = :d ORDER BY attempt",
        d=document_id,
    ).all()


async def test_a_document_is_indexed_with_sections_chunks_and_vectors(ingest, upload, sql) -> None:
    doc = upload("review.md", REVIEW)

    assert await ingest(doc) == "indexed"

    row = sql(
        "SELECT status, error, embedding_model, pipeline_version, indexed_at"
        " FROM documents WHERE id = :d",
        d=doc,
    ).one()
    assert row[:4] == ("indexed", None, "text-embedding-ada-002", PIPELINE_VERSION)
    assert row.indexed_at is not None
    chunks = chunks_of(sql, doc)
    assert [(c[1], c[6]) for c in chunks] == [
        ("Risks", "[Bob Reynolds | Bid Review | Risks]"),
        ("Decision", "[Bob Reynolds | Bid Review | Decision]"),
    ]
    assert {c[8] for c in chunks} == {EMBEDDING_DIM}
    assert jobs_of(sql, doc) == [("succeeded", 1)]


async def test_pdf_pages_are_kept_for_citations(ingest, upload, sql) -> None:
    doc = upload("notes.pdf", (FIXTURES / "notes.pdf").read_bytes())

    assert await ingest(doc) == "indexed"

    assert [(c[2], c[5]) for c in chunks_of(sql, doc)] == [(1, 1), (2, 2)]


async def test_reprocessing_replaces_chunks_and_a_failure_keeps_them(ingest, upload, sql) -> None:
    doc = upload("review.md", REVIEW)
    await ingest(doc)
    first = chunks_of(sql, doc)

    # replaced, not added to
    assert await ingest(doc) == "indexed"
    assert chunks_of(sql, doc) == first

    # the old chunks stay searchable when a reprocess fails
    assert await ingest(doc, Broken()) == "failed"
    assert chunks_of(sql, doc) == first
    status = sql("SELECT status, error FROM documents WHERE id = :d", d=doc).one()
    assert tuple(status) == ("indexed", "The embedding service failed, try again later")
    assert jobs_of(sql, doc) == [("succeeded", 1), ("succeeded", 2), ("failed", 3)]
    failure = sql("SELECT step, error, details FROM ingestion_failures").one()
    assert failure[:2] == ("embed", "The embedding service failed, try again later")
    assert failure.details == {"type": "EmbeddingError", "cause": "RuntimeError"}


async def test_an_unreadable_file_fails_and_can_be_retried(ingest, upload, sql, tmp_path) -> None:
    doc = upload("review.md", REVIEW)
    stored = tmp_path / "uploads" / "stored.md"
    shutil.move(stored, tmp_path / "away.md")

    assert await ingest(doc) == "failed"
    status = sql("SELECT status, error FROM documents WHERE id = :d", d=doc).one()
    assert tuple(status) == ("failed", "review.md: file could not be read")
    assert sql("SELECT step FROM ingestion_failures").scalar_one() == "load"

    shutil.move(tmp_path / "away.md", stored)
    assert await ingest(doc) == "indexed"
    assert jobs_of(sql, doc) == [("failed", 1), ("succeeded", 2)]


async def test_a_document_already_running_is_not_started_twice(ingest, upload, sql) -> None:
    doc = upload("review.md", REVIEW)
    sql(
        "INSERT INTO ingestion_jobs (document_id, step, status, started_at)"
        " VALUES (:d, 'ingest', 'running', now())",
        d=doc,
    )

    assert await ingest(doc) == "running"
    assert jobs_of(sql, doc) == [("running", 1)]
    assert chunks_of(sql, doc) == []


async def test_an_interrupted_run_does_not_block_a_retry(ingest, upload, sql) -> None:
    doc = upload("review.md", REVIEW)
    sql(
        "INSERT INTO ingestion_jobs (document_id, step, status, started_at)"
        " VALUES (:d, 'ingest', 'running', now() - interval '2 hours')",
        d=doc,
    )

    assert await ingest(doc) == "indexed"
    assert jobs_of(sql, doc) == [("failed", 1), ("succeeded", 2)]
    assert sql("SELECT step, error FROM ingestion_failures").one() == ("ingest", "Interrupted")


async def test_a_missing_document_is_reported(ingest) -> None:
    assert await ingest(999_999) == "missing"


async def test_reindexing_redoes_documents_embedded_with_another_model(
    ingest, upload, sql, pipeline
) -> None:
    old, current = upload("old.md", REVIEW), upload("current.md", REVIEW)
    assert await ingest(old) == "indexed"
    assert await ingest(current) == "indexed"
    sql("UPDATE documents SET embedding_model = 'gemini-embedding-001' WHERE id = :d", d=old)

    settings, sessions = pipeline
    assert await reindex(settings, sessions, FAKE) == {"indexed": 1}
    models = sql("SELECT embedding_model FROM documents ORDER BY id").scalars().all()
    assert models == ["text-embedding-ada-002"] * 2
    assert jobs_of(sql, current) == [("succeeded", 1)]


# employees (EmployeeExtraction.md)

SYNTHETIC = Path(__file__).parents[2] / "sample-data" / "synthetic"
JANE_PROFILE = """# Persona Profile — Jane Doe, PE

## 1. Identity

| Field | Value |
|---|---|
| Name | Jane Doe, PE |
| Title | Senior Principal, Civil Engineering |
| Base | Connecticut office |
""".encode()
EMPLOYEE = "SELECT full_name, title, office, discipline, discipline_model FROM employees"


async def test_a_profile_fills_its_employee(ingest, upload, sql) -> None:
    # the upload fixture's employee is "Bob Reynolds", with no login on the row
    doc = upload("persona_profile_jane_doe.md", JANE_PROFILE)

    assert await ingest(doc) == "indexed"

    assert sql(EMPLOYEE).one() == (
        "Jane Doe",
        "Senior Principal, Civil Engineering",
        "Connecticut",
        "civil",
        "rules",
    )
    assert sql("SELECT doc_type FROM documents").scalar_one() == "profile"


async def test_only_a_profile_changes_the_employee(ingest, upload, sql) -> None:
    doc = upload("email_01.md", JANE_PROFILE)

    assert await ingest(doc) == "indexed"

    assert sql(EMPLOYEE).one() == ("Bob Reynolds", None, None, None, None)
    assert sql("SELECT doc_type FROM documents").scalar_one() is None


async def test_a_profile_never_renames_someone_who_logs_in(ingest, upload, sql) -> None:
    doc = upload("persona_profile_jane_doe.md", JANE_PROFILE)
    user = sql(
        "INSERT INTO users (email, hashed_password) VALUES ('b@example.com', 'x') RETURNING user_id"
    ).scalar_one()
    sql("UPDATE employees SET user_id = :u", u=user)

    assert await ingest(doc) == "indexed"

    # someone else's profile leaves the row alone, the name is kept on the document
    assert sql(EMPLOYEE).one() == ("Bob Reynolds", None, None, None, None)
    assert sql("SELECT fields FROM documents").scalar_one() == {"employee_name": "Jane Doe"}


def test_is_profile() -> None:
    assert is_profile("persona_profile_jane_doe.md")
    assert is_profile("Bob_Reynolds_Persona_Profile.md")
    assert is_profile("00_Persona_Profile_Karen_Walsh.md")
    assert not is_profile("CANON_reference.md")
    assert not is_profile("email_01.md")


def test_merge_name() -> None:
    assert merge_name("jane@example.com", "Jane Doe", linked=True) == "Jane Doe"
    assert merge_name("Jane", "Jane Doe", linked=True) == "Jane Doe"
    assert merge_name("Jane Doe", "Jane", linked=True) == "Jane Doe"
    assert merge_name("Bob", "Robert Reynolds", linked=True) is None
    assert merge_name("Bob", "Robert Reynolds", linked=False) == "Robert Reynolds"


def test_from_profile_skips_table_headers() -> None:
    # the cast list, with no identity table above it
    cast = from_profile("| Name | Role |\n|---|---|\n| Jane Doe, PE | Senior Principal |\n")
    assert cast.full_name is None
    path = SYNTHETIC / "Jane_Doe/01_Persona_Profile/persona_profile_jane_doe.md"
    assert from_profile(path.read_text(encoding="utf-8")) == EmployeeInfo(
        full_name="Jane Doe",
        title="Senior Principal, Civil Engineering",
        office="Connecticut",
        discipline="civil",
    )


def test_from_profile_reads_every_synthetic_persona() -> None:
    found = {
        path.parent.parent.name: from_profile(path.read_text(encoding="utf-8"))
        for path in SYNTHETIC.glob("*/01_Persona_Profile/*.md")
        if is_profile(path.name)
    }
    assert {name: (info.full_name, info.office) for name, info in found.items()} == {
        "Bob_Reynolds": ("Robert Charles Reynolds", "Chicago"),
        "Jane_Doe": ("Jane Doe", "Connecticut"),
        "John_Smith": ("John Smith", "Los Angeles, CA"),
        "Karen_Walsh": ("Karen Walsh", "Parsippany, NJ"),
        "Sarah_Mitchell": ("Sarah Elizabeth Mitchell", "Chicago"),
    }
    assert found["Bob_Reynolds"].discipline == "business development"
    assert found["Karen_Walsh"].discipline == "operations"
    assert found["John_Smith"].discipline == "geotechnical"
    assert found["Sarah_Mitchell"].discipline == "environmental"
