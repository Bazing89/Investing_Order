"""Uploading a file starts its ingestion. TestClient runs background tasks before the call
returns, so by the time upload() comes back the pipeline has finished."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings

from app.api.deps import get_embeddings
from app.api.routes import documents
from app.core.config import Settings, get_settings
from app.main import app
from tests.test_documents import login, upload

NOTES = (
    "notes.md",
    b"# Bid Review\n\n## Risks\n\nSoft clay by the river.\n\n## Decision\n\nNo-go on the bid.",
    "text/markdown",
)


class Broken(Embeddings):
    """An embedding model whose api is always down."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("service down")

    def embed_query(self, text: str) -> list[float]:
        raise RuntimeError("service down")


# uploads (and so the files the pipeline reads) go to a temp folder
@pytest.fixture
def storage_root(client: TestClient, tmp_path: Path) -> Iterator[Path]:
    settings = Settings(_env_file=None, storage_root=str(tmp_path))
    app.dependency_overrides[get_settings] = lambda: settings
    yield tmp_path


# the document's status, error and number of saved chunks
def processed(sql, document_id: int) -> tuple:
    return sql(
        "SELECT d.status, d.error, count(c.id) FROM documents d"
        " LEFT JOIN sections s ON s.document_id = d.id"
        " LEFT JOIN chunks c ON c.section_id = s.id"
        " WHERE d.id = :d GROUP BY d.id",
        d=document_id,
    ).one()


def test_batch_upload_indexes_each_file_and_skips_duplicates(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    other = ("other.txt", b"Piles went down twenty metres.", "text/plain")
    response = upload(client, jane, NOTES, other)

    assert response.status_code == 201
    doc = response.json()[0]
    # the response is sent before processing starts
    assert doc["status"] == "uploaded"

    status, error, chunks = processed(sql, doc["id"])
    assert (status, error) == ("indexed", None)
    assert chunks == 2  # one per section: Risks, Decision
    job = sql(
        "SELECT status, attempt FROM ingestion_jobs WHERE document_id = :d", d=doc["id"]
    ).one()
    assert tuple(job) == ("succeeded", 1)
    assert client.get(f"/api/documents/{doc['id']}", headers=jane).json()["status"] == "ready"

    assert [processed(sql, d["id"])[0] for d in response.json()] == ["indexed", "indexed"]
    duplicate = upload(client, jane, NOTES)
    assert duplicate.status_code == 201
    assert duplicate.json() == []
    assert sql("SELECT count(*) FROM ingestion_jobs").scalar_one() == 2


def test_unreadable_file_fails_with_a_reason(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    pdf = ("report.pdf", b"%PDF-1.4 fake report", "application/pdf")
    doc = upload(client, jane, pdf).json()[0]

    status, error, chunks = processed(sql, doc["id"])
    assert status == "failed"
    assert error.startswith("report.pdf:")
    assert chunks == 0
    shown = client.get(f"/api/documents/{doc['id']}", headers=jane).json()
    assert shown["status"] == "failed" and shown["error"] == error


def test_embedding_outage_fails_the_document(client, sql, storage_root) -> None:
    app.dependency_overrides[get_embeddings] = lambda: Broken()
    jane = login(client, sql, "jane@example.com")
    doc = upload(client, jane, NOTES).json()[0]

    status, error, chunks = processed(sql, doc["id"])
    assert status == "failed" and error and chunks == 0


def test_duplicate_upload_starts_nothing(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    upload(client, jane, NOTES)
    # same file again: skipped, nothing new is saved or processed
    assert upload(client, jane, NOTES).json() == []

    assert sql("SELECT count(*) FROM ingestion_jobs").scalar() == 1


def test_pipeline_crash_doesnt_break_the_upload(client, sql, storage_root, monkeypatch) -> None:
    async def crash(*args, **kwargs):
        raise RuntimeError("database down")

    monkeypatch.setattr(documents, "ingest_document", crash)
    jane = login(client, sql, "jane@example.com")
    response = upload(client, jane, NOTES)

    # the error is logged, the upload itself still succeeded
    assert response.status_code == 201
    assert processed(sql, response.json()[0]["id"])[0] == "uploaded"
