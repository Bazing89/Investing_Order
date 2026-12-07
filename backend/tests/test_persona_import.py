"""Portfolio imports create usable library personas without creating interview sessions."""

import io
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock

from app.services import raptor
from tests.test_documents import login, make_zip, profile, storage_root, upload  # noqa: F401


def test_bob_sample_becomes_one_published_private_persona_with_all_34_sources(
    client,
    sql,
    storage_root,  # noqa: F811
    monkeypatch,
):
    # Exercise the real portfolio and ingestion; summaries are a separate model-driven job.
    rebuild = AsyncMock()
    monkeypatch.setattr(raptor, "rebuild", rebuild)
    root = Path(__file__).resolve().parents[2] / "sample-data/synthetic/Bob_Reynolds"
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as zipped:
        for path in root.rglob("*"):
            if path.is_file():
                zipped.write(path, path.relative_to(root.parent))
        zipped.writestr("__MACOSX/._Bob_Reynolds", b"junk")
    admin = login(client, sql, "admin@example.com", role="admin")
    colleague = login(client, sql, "colleague@example.com")
    portfolio = ("Bob_Reynolds.zip", archive.getvalue(), "application/zip")
    response = upload(client, admin, portfolio, import_personas="true")
    assert response.status_code == 201, response.text
    assert len(response.json()) == 34
    [persona] = client.get("/api/personas", headers=admin).json()
    assert (persona["name"], persona["source_count"], persona["published"]) == (
        "Robert Charles Reynolds",
        34,
        True,
    )
    assert sql("SELECT count(*) FROM documents WHERE status = 'indexed'").scalar_one() == 34
    assert sql("SELECT count(*) FROM interviews").scalar_one() == 0
    assert sql("SELECT count(*) FROM users").scalar_one() == 2
    assert sql("SELECT count(*) FROM employees WHERE user_id IS NOT NULL").scalar_one() == 0
    [revision] = client.get(f"/api/personas/{persona['id']}/revisions", headers=admin).json()
    assert revision["status"] == "approved"
    assert "Business Development" in revision["profile"]
    assert revision["source_document_ids"]
    assert persona["published_at"]
    assert persona["visibility"] == "private"
    assert not persona["paused"]
    detail = client.get(f"/api/personas/{persona['id']}", headers=admin).json()
    assert detail["profile"] == revision["profile"]
    assert sql(
        "SELECT r.reviewed_by = p.owner_id AND r.reviewed_at IS NOT NULL "
        "AND r.submitted_at IS NOT NULL FROM personas p "
        "JOIN persona_revisions r ON r.id = p.published_revision_id"
    ).scalar_one()
    assert client.get("/api/personas", headers=colleague).json() == []
    rebuild.assert_awaited_once()

    # An edited profile survives a repeat import, and documents and personas stay unique.
    sql(
        "UPDATE persona_revisions SET profile = 'Reviewed Bob profile' WHERE persona_id = :p",
        p=persona["id"],
    )
    assert upload(client, admin, portfolio, import_personas="true").json() == []
    assert sql("SELECT count(*) FROM personas").scalar_one() == 1
    assert sql("SELECT count(*) FROM persona_sources").scalar_one() == 34
    assert sql("SELECT profile FROM persona_revisions").scalar_one() == "Reviewed Bob profile"
    [reimported] = client.get("/api/personas", headers=admin).json()
    assert reimported["published_at"] == persona["published_at"]
    assert reimported["published"]
    assert sql("SELECT count(*) FROM persona_revisions").scalar_one() == 1


def test_explicit_import_rejects_a_zip_without_a_named_profile(client, sql, storage_root):  # noqa: F811
    admin = login(client, sql, "admin@example.com", role="admin")
    response = upload(
        client,
        admin,
        ("notes.zip", make_zip({"notes.md": b"Notes"}), "application/zip"),
        import_personas="true",
    )
    assert response.status_code == 422
    assert sql("SELECT count(*) FROM documents").scalar_one() == 0
    assert sql("SELECT count(*) FROM employees").scalar_one() == 0


def test_zip_import_can_chat_without_a_separate_publish_step(
    client,
    reply,
    sql,
    storage_root,  # noqa: F811
    monkeypatch,
):
    monkeypatch.setattr(raptor, "rebuild", AsyncMock())
    admin = login(client, sql, "admin@example.com", role="admin")
    zipped = make_zip({"Bob_Persona_Profile.md": profile("Bob Reynolds")})
    response = upload(client, admin, ("bob.zip", zipped, "application/zip"))
    assert response.status_code == 201, response.text
    [persona] = client.get("/api/personas", headers=admin).json()

    response = client.post(
        "/api/chat",
        headers=admin,
        json={
            "messages": [{"role": "user", "content": "Can you help?"}],
            "persona_id": persona["id"],
        },
    )
    assert response.status_code == 200, response.text
    assert '"type": "token"' in response.text


def test_an_import_failure_leaves_no_persona_or_files(client, sql, storage_root):  # noqa: F811
    admin = login(client, sql, "admin@example.com", role="admin")
    zipped = make_zip(
        {"Bob_Persona_Profile.md": profile("Bob Reynolds"), "large.md": b"x" * (1024 * 1024 + 1)}
    )
    assert upload(client, admin, ("bob.zip", zipped, "application/zip")).status_code == 413
    for table in ("employees", "personas", "documents", "persona_sources", "persona_revisions"):
        assert sql(f"SELECT count(*) FROM {table}").scalar_one() == 0
    assert not list(storage_root.rglob("*.*"))
