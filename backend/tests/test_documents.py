import asyncio
import io
import zipfile
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.documents import delete_document
from app.core.config import BACKEND_DIR, Settings, get_settings
from app.main import app
from app.models import Document, Employee, User
from app.services import archive, storage
from app.services.ingestion import register

PDF = ("report.pdf", b"%PDF-1.4 fake report", "application/pdf")


@pytest.fixture
def storage_root(client: TestClient, tmp_path: Path) -> Iterator[Path]:
    # uploads go to a temp folder, with a 1 MB limit so the size check is easy to hit
    settings = Settings(storage_root=str(tmp_path), max_upload_mb=1)
    app.dependency_overrides[get_settings] = lambda: settings
    yield tmp_path


# registers and logs in a user, returns their auth header
def login(client: TestClient, sql, email: str, role: str | None = None) -> dict:
    name = email.split("@")[0].title()
    password = "supersecret123"
    client.post("/api/auth/register", json={"email": email, "password": password, "name": name})
    if role:
        sql("UPDATE users SET role = :role WHERE email = :email", role=role, email=email)
    token = client.post("/api/auth/login", json={"email": email, "password": password}).json()
    return {"Authorization": f"Bearer {token['access_token']}"}


def upload(client: TestClient, headers: dict, *files, **form):
    return client.post(
        "/api/documents", headers=headers, files=[("files", f) for f in files], data=form
    )


# upload


def test_upload_goes_on_your_own_profile(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    response = upload(client, jane, PDF, ("notes.md", b"# notes", "text/markdown"))

    assert response.status_code == 201
    docs = response.json()
    assert [d["filename"] for d in docs] == ["report.pdf", "notes.md"]
    assert docs[0]["title"] == "report"
    assert docs[0]["status"] == "uploaded"
    assert docs[0]["confidentiality"] == "private"
    assert docs[0]["employee"]["full_name"] == "Jane"
    assert "raw_path" not in docs[0]
    # both files went to the same profile, which was made on the first upload
    assert docs[0]["employee"]["id"] == docs[1]["employee"]["id"]
    assert len(list((storage_root / "uploads").rglob("*"))) == 3  # folder + 2 files

    second = upload(client, jane, ("other.txt", b"other", "text/plain"))
    assert second.status_code == 201
    assert second.json()[0]["employee"]["id"] == docs[0]["employee"]["id"]


def test_upload_rejects_unsupported_type(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    response = upload(client, jane, PDF, ("virus.exe", b"MZ", "application/octet-stream"))

    assert response.status_code == 415
    # nothing saved, not even the good file
    assert not list(storage_root.rglob("*.*"))


def test_upload_rejects_too_large_file(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    big = ("big.pdf", b"x" * (1024 * 1024 + 1), "application/pdf")
    response = upload(client, jane, PDF, big)

    assert response.status_code == 413
    assert not list(storage_root.rglob("*.*"))
    assert client.get("/api/documents", headers=jane).json() == []


# the 413 still reaches the client even if cleaning up the first file fails
def test_failed_cleanup_keeps_the_real_error(client, sql, storage_root, monkeypatch) -> None:
    def broken_delete(path) -> None:
        raise OSError("file is locked")

    monkeypatch.setattr(storage, "delete", broken_delete)
    jane = login(client, sql, "jane@example.com")
    big = ("big.pdf", b"x" * (1024 * 1024 + 1), "application/pdf")
    response = upload(client, jane, PDF, big)

    assert response.status_code == 413
    assert client.get("/api/documents", headers=jane).json() == []


# two first uploads at once: this request misses the profile, its insert hits the
# unique user_id, and it should fall back to the profile the other request made
def test_upload_survives_profile_race(client, sql, storage_root, monkeypatch) -> None:
    jane = login(client, sql, "jane@example.com")
    profile_id = upload(client, jane, PDF).json()[0]["employee"]["id"]

    real_scalar = AsyncSession.scalar
    missed = []

    async def scalar(self, statement, *args, **kwargs):
        if not missed and statement.column_descriptions[0]["entity"] is Employee:
            missed.append(True)
            return None  # pretend the other request hasn't committed the profile yet
        return await real_scalar(self, statement, *args, **kwargs)

    monkeypatch.setattr(AsyncSession, "scalar", scalar)
    response = upload(client, jane, ("notes.md", b"# notes", "text/markdown"))

    assert missed
    assert response.status_code == 201
    assert response.json()[0]["employee"]["id"] == profile_id


# a name of only spaces falls back to the email instead of breaking the profile insert
def test_blank_name_uses_email_for_profile(client, sql, storage_root) -> None:
    password = "supersecret123"
    client.post(
        "/api/auth/register",
        json={"email": "blank@example.com", "password": password, "name": "   "},
    )
    token = client.post(
        "/api/auth/login", json={"email": "blank@example.com", "password": password}
    ).json()
    response = upload(client, {"Authorization": f"Bearer {token['access_token']}"}, PDF)

    assert response.status_code == 201
    assert response.json()[0]["employee"]["full_name"] == "blank@example.com"


# browsers strip NUL bytes, so this builds the multipart body by hand
def test_upload_rejects_nul_in_filename(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    body = (
        b'--XX\r\nContent-Disposition: form-data; name="files"; filename="a\x00b.pdf"\r\n'
        b"Content-Type: application/pdf\r\n\r\n%PDF x\r\n--XX--\r\n"
    )
    headers = {**jane, "Content-Type": "multipart/form-data; boundary=XX"}
    response = client.post("/api/documents", headers=headers, content=body)

    assert response.status_code == 422
    assert not list(storage_root.rglob("*.*"))


def test_upload_rejects_empty_file(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    response = upload(client, jane, ("empty.txt", b"", "text/plain"))

    assert response.status_code == 422


def test_upload_skips_duplicate_files(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    upload(client, jane, PDF)
    notes = ("notes.md", b"# notes", "text/markdown")
    # a copy of an earlier upload, and the same file twice in this one
    response = upload(client, jane, ("copy.pdf", PDF[1], "application/pdf"), notes, notes)

    assert response.status_code == 201
    assert [d["filename"] for d in response.json()] == ["notes.md"]
    assert len(client.get("/api/documents", headers=jane).json()) == 2
    assert len(list(storage_root.rglob("*.*"))) == 2
    # nothing new at all is still fine, just empty
    again = upload(client, jane, PDF)
    assert (again.status_code, again.json()) == (201, [])
    assert len(list(storage_root.rglob("*.*"))) == 2


def test_upload_takes_more_than_twenty_files(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    files = [(f"note_{n}.md", f"# note {n}".encode(), "text/markdown") for n in range(30)]

    response = upload(client, jane, *files)

    assert response.status_code == 201
    assert len(response.json()) == 30


def make_zip(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, content in members.items():
            zf.writestr(name, content)
    return buffer.getvalue()


PORTFOLIO = make_zip(
    {
        "Jane_Doe/": b"",
        "Jane_Doe/01_Persona_Profile/persona_profile_jane_doe.md": b"# Jane",
        "Jane_Doe/02_Emails/email_01.md": b"# Email",
        "Jane_Doe/05_Knowledge_Documents/review.pdf": b"%PDF-1.4 review",
        "Jane_Doe/06_Evaluation/Ground_Truth_Evaluation_Guide.md": b"# answers",
        "Jane_Doe/07_Metadata/Corpus_Metadata_Catalogue.md": b"# catalogue",
        "Jane_Doe/budget.xlsx": b"unsupported spreadsheet",
        "__MACOSX/Jane_Doe/._email_01.md": b"junk",
        "Jane_Doe/.DS_Store": b"junk",
    }
)


def test_zip_upload_adds_each_document_inside(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com", role="admin")
    response = upload(client, jane, ("jane.zip", PORTFOLIO, "application/zip"), PDF)

    assert response.status_code == 201
    # eval files, junk and unsupported types are left out
    assert [d["filename"] for d in response.json()] == [
        "persona_profile_jane_doe.md",
        "email_01.md",
        "review.pdf",
        "report.pdf",
    ]
    assert sql("SELECT source_path FROM documents ORDER BY id").scalars().all() == [
        "jane.zip/Jane_Doe/01_Persona_Profile/persona_profile_jane_doe.md",
        "jane.zip/Jane_Doe/02_Emails/email_01.md",
        "jane.zip/Jane_Doe/05_Knowledge_Documents/review.pdf",
        None,
    ]
    # the api returns it too, so the documents page can group a zip's files under the zip
    assert [d["source_path"] for d in response.json()] == [
        "jane.zip/Jane_Doe/01_Persona_Profile/persona_profile_jane_doe.md",
        "jane.zip/Jane_Doe/02_Emails/email_01.md",
        "jane.zip/Jane_Doe/05_Knowledge_Documents/review.pdf",
        None,
    ]
    # the zip itself is never stored, only what's in it
    assert sorted(p.suffix for p in storage_root.rglob("*.*")) == [".md", ".md", ".pdf", ".pdf"]


def test_zip_upload_again_only_adds_new_files(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com", role="admin")
    upload(client, jane, ("jane.zip", PORTFOLIO, "application/zip"))
    bigger = make_zip({"Jane_Doe/02_Emails/email_01.md": b"# Email", "notes.txt": b"new"})

    response = upload(client, jane, ("jane.zip", bigger, "application/zip"))

    assert [d["filename"] for d in response.json()] == ["notes.txt"]
    assert len(list(storage_root.rglob("*.*"))) == 4
    again = upload(client, jane, ("jane.zip", bigger, "application/zip"))
    assert (again.status_code, again.json()) == (201, [])
    assert len(list(storage_root.rglob("*.*"))) == 4


def test_upload_rejects_bad_zips(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    not_zip = upload(client, jane, ("broken.zip", b"not a zip", "application/zip"))
    nothing = upload(client, jane, ("sheets.zip", make_zip({"a.xlsx": b"x"}), "application/zip"))

    assert not_zip.status_code == nothing.status_code == 422
    assert not list(storage_root.rglob("*.*"))


def test_zip_member_over_the_size_limit_fails_the_upload(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    big = make_zip({"ok.md": b"# ok", "big.txt": b"x" * (1024 * 1024 + 1)})

    response = upload(client, jane, ("big.zip", big, "application/zip"))

    assert response.status_code == 413
    assert not list(storage_root.rglob("*.*"))


def test_zip_with_too_many_files_is_refused() -> None:
    many = make_zip({f"{n}.md": b"#" for n in range(4)})
    with pytest.raises(archive.ArchiveError, match="more than 3 files"):
        archive.members(io.BytesIO(many), "many.zip", max_files=3, max_total_bytes=10**6)


def test_zip_member_names_cannot_escape_the_uploads_folder() -> None:
    zipped = make_zip(
        {"../../etc/a.md": b"# x", "..\\win\\b.txt": b"x", "Jane\\notes\\c.txt": b"x"}
    )
    entries = archive.members(io.BytesIO(zipped), "a.zip", max_files=10, max_total_bytes=10**6)
    # ".." paths are skipped, and a stored name never keeps its folders
    assert [e.name for e in entries] == ["c.txt"]


# persona portfolios (EmployeeExtraction.md "Registration")


def profile(name: str) -> bytes:
    return f"# Persona Profile\n\n| Field | Value |\n|---|---|\n| Name | {name}, PE |\n".encode()


EMPLOYEES = "SELECT full_name, user_id IS NULL FROM employees ORDER BY id"


def test_portfolio_goes_on_the_persona_not_the_uploader(client, sql, storage_root) -> None:
    sam = login(client, sql, "sam@example.com", role="admin")
    response = upload(
        client,
        sam,
        ("persona_profile_jane_doe.md", profile("Jane Doe"), "text/markdown"),
        ("email_01.md", b"# Email", "text/markdown"),
    )

    assert response.status_code == 201
    assert {d["employee"]["full_name"] for d in response.json()} == {"Jane Doe"}
    # no login on the persona; sam has no profile of their own yet
    assert sql(EMPLOYEES).all() == [("Jane Doe", True)]
    assert len(client.get("/api/documents", headers=sam).json()) == 2
    [persona] = client.get("/api/personas", headers=sam).json()
    assert (persona["name"], persona["source_count"], persona["published"]) == (
        "Jane Doe",
        2,
        True,
    )
    assert (
        sql("SELECT count(*) FROM persona_revisions WHERE profile LIKE '%Jane Doe%'").scalar_one()
        == 1
    )


def test_zip_of_several_portfolios_makes_one_employee_each(client, sql, storage_root) -> None:
    sam = login(client, sql, "sam@example.com", role="admin")
    zipped = make_zip(
        {
            "Jane_Doe/01_Persona_Profile/persona_profile_jane_doe.md": profile("Jane Doe"),
            "Jane_Doe/02_Emails/email_01.md": b"# Jane email",
            "Bob_Reynolds/Bob_Reynolds_Persona_Profile.md": profile("Robert Reynolds"),
            "Bob_Reynolds/email_01.md": b"# Bob email",
        }
    )

    docs = upload(client, sam, ("personas.zip", zipped, "application/zip")).json()

    assert {(d["filename"], d["employee"]["full_name"]) for d in docs} == {
        ("persona_profile_jane_doe.md", "Jane Doe"),
        ("email_01.md", "Jane Doe"),
        ("Bob_Reynolds_Persona_Profile.md", "Robert Reynolds"),
        ("email_01.md", "Robert Reynolds"),
    }
    # uploading jane again reuses her employee
    again = make_zip({"Jane_Doe/persona_profile_jane_doe.md": profile("Jane Doe"), "n.md": b"#"})
    [new] = upload(client, sam, ("jane.zip", again, "application/zip")).json()
    assert new["employee"]["full_name"] == "Jane Doe"
    assert len(sql(EMPLOYEES).all()) == 2
    personas = client.get("/api/personas", headers=sam).json()
    assert {(p["name"], p["source_count"]) for p in personas} == {
        ("Jane Doe", 3),
        ("Robert Reynolds", 2),
    }
    assert sql("SELECT count(*) FROM persona_revisions").scalar_one() == 2


def test_your_own_portfolio_goes_on_your_profile(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com", role="admin")
    [doc] = upload(
        client, jane, ("persona_profile_jane_doe.md", profile("Jane Doe"), "text/markdown")
    ).json()

    assert doc["employee"]["full_name"] == "Jane"
    # still your linked row, and ingestion (run by the test client) gave it the fuller name
    assert sql(EMPLOYEES).all() == [("Jane Doe", False)]


def test_profiles_of_two_people_in_one_group_are_refused(client, sql, storage_root) -> None:
    sam = login(client, sql, "sam@example.com", role="admin")
    response = upload(
        client,
        sam,
        ("persona_profile_jane_doe.md", profile("Jane Doe"), "text/markdown"),
        ("Bob_Reynolds_Persona_Profile.md", profile("Robert Reynolds"), "text/markdown"),
    )

    assert response.status_code == 422
    assert sql(EMPLOYEES).all() == []
    assert not list(storage_root.rglob("*.*"))


def test_only_admins_can_add_to_imported_personas(client, sql, storage_root) -> None:
    sam = login(client, sql, "sam@example.com", role="admin")
    [doc] = upload(
        client, sam, ("persona_profile_jane_doe.md", profile("Jane Doe"), "text/markdown")
    ).json()
    persona = doc["employee"]["id"]
    later = ("email_02.md", b"# later", "text/markdown")

    assert upload(client, sam, later, employee_id=persona).status_code == 201
    other = login(client, sql, "other@example.com")
    assert upload(client, other, later, employee_id=persona).status_code == 404
    # nor by uploading a profile with the same name
    denied = upload(
        client, other, ("persona_profile_jane_doe.md", profile("Jane Doe"), "text/markdown")
    )
    assert denied.status_code == 403
    assert sql("SELECT count(*) FROM personas").scalar_one() == 1


@pytest.mark.parametrize("role", ["user", "executive"])
def test_nonadmins_cannot_import_portfolios_even_with_an_explicit_employee(
    client, sql, storage_root, role
) -> None:
    user = login(client, sql, "jane@example.com", role=role)
    employee = upload(client, user, ("notes.md", b"My work", "text/markdown")).json()[0][
        "employee"
    ]["id"]
    zipped = make_zip({"Bob/Bob_Persona_Profile.md": profile("Bob Reynolds")})
    for target in ({}, {"employee_id": employee}):
        response = upload(client, user, ("bob.zip", zipped, "application/zip"), **target)
        assert response.status_code == 403
    assert sql("SELECT count(*) FROM employees").scalar_one() == 1
    assert sql("SELECT count(*) FROM documents").scalar_one() == 1
    assert sql("SELECT count(*) FROM personas").scalar_one() == 0


def test_profile_names_by_group() -> None:
    def entry(name: str, group: str) -> archive.Entry:
        return archive.Entry(name, lambda: io.BytesIO(), group=group)

    entries = [
        entry("persona_profile_jane.md", "a.zip/Jane"),
        entry("Jane_Persona_Profile.md", "a.zip/Jane"),
        entry("email.md", "a.zip/Jane"),
        entry("persona_profile_bob.md", "a.zip/Bob"),
    ]
    names = {0: "Jane", 1: "Jane Doe", 3: None}
    assert register.profile_entries(entries) == [0, 1, 3]
    # the fullest spelling wins, and a profile with no name decides nothing
    assert register.profile_names(entries, names) == {"a.zip/Jane": "Jane Doe"}
    with pytest.raises(register.RegistrationError):
        register.profile_names(entries, {0: "Jane Doe", 1: "Bob Reynolds"})


def test_profile_name_reads_the_labelled_name() -> None:
    entry = archive.Entry("persona_profile_jane.md", lambda: io.BytesIO(profile("Dr. Jane Doe")))
    assert register.profile_name(entry, max_bytes=10**6) == "Jane Doe"
    assert register.profile_name(entry, max_bytes=5) is None
    assert not register.same_person("jane@example.com", "Jane Doe")


def test_upload_needs_login(client, storage_root) -> None:
    response = client.post("/api/documents", files=[("files", PDF)])

    assert response.status_code == 401


def test_member_cannot_upload_to_someone_elses_profile(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    jane_profile = upload(client, jane, PDF).json()[0]["employee"]["id"]

    response = upload(client, bob, ("b.txt", b"b", "text/plain"), employee_id=jane_profile)

    assert response.status_code == 404


def test_admin_can_upload_for_someone_else(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    jane_profile = upload(client, jane, PDF).json()[0]["employee"]["id"]

    response = upload(client, admin, ("a.txt", b"a", "text/plain"), employee_id=jane_profile)

    assert response.status_code == 201
    assert response.json()[0]["employee"]["id"] == jane_profile
    # jane sees the file the admin put on her profile
    assert len(client.get("/api/documents", headers=jane).json()) == 2
    doc_id = response.json()[0]["id"]
    assert client.delete(f"/api/documents/{doc_id}", headers=jane).status_code == 403
    assert client.delete(f"/api/documents/{doc_id}", headers=admin).status_code == 204


# who sees what


def test_private_documents_are_only_visible_to_owner_and_admin(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    doc_id = upload(client, jane, PDF).json()[0]["id"]

    assert [d["id"] for d in client.get("/api/documents", headers=jane).json()] == [doc_id]
    assert [d["id"] for d in client.get("/api/documents", headers=admin).json()] == [doc_id]
    assert client.get("/api/documents", headers=bob).json() == []
    assert client.get(f"/api/documents/{doc_id}", headers=bob).status_code == 404
    assert client.get(f"/api/documents/{doc_id}/download", headers=bob).status_code == 404


def test_public_and_granted_documents_are_visible(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    public_id, granted_id = [
        d["id"] for d in upload(client, jane, PDF, ("g.txt", b"g", "text/plain")).json()
    ]
    sql("UPDATE documents SET confidentiality = 'public' WHERE id = :id", id=public_id)
    sql(
        "INSERT INTO document_access (document_id, user_id) "
        "SELECT :id, user_id FROM users WHERE email = 'bob@example.com'",
        id=granted_id,
    )

    visible = {d["id"] for d in client.get("/api/documents", headers=bob).json()}

    assert visible == {public_id, granted_id}


def test_filters_narrow_the_list(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    doc = upload(client, jane, PDF).json()[0]
    sql("UPDATE documents SET project_no = 'P-100' WHERE id = :id", id=doc["id"])

    by_employee = client.get(
        "/api/documents", headers=admin, params={"employee_id": doc["employee"]["id"]}
    )
    by_project = client.get("/api/documents", headers=admin, params={"project_no": "P-999"})

    assert [d["id"] for d in by_employee.json()] == [doc["id"]]
    assert by_project.json() == []


# detail, status and download


def test_get_document_maps_pipeline_status(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    doc_id = upload(client, jane, PDF).json()[0]["id"]

    for internal, shown in [("cleaned", "processing"), ("indexed", "ready"), ("failed", "failed")]:
        sql("UPDATE documents SET status = :s WHERE id = :id", s=internal, id=doc_id)
        response = client.get(f"/api/documents/{doc_id}", headers=jane)
        assert response.status_code == 200
        assert response.json()["status"] == shown


def test_owner_can_download_original_file(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    doc_id = upload(client, jane, PDF).json()[0]["id"]

    response = client.get(f"/api/documents/{doc_id}/download", headers=jane)

    assert response.status_code == 200
    assert response.content == PDF[1]
    assert "report.pdf" in response.headers["content-disposition"]


# the path is saved relative to the storage root, so the same row works in docker (/data)
# and locally (backend/data), and the download doesn't care which folder the server started in
def test_stored_path_is_relative_to_storage(client, sql, storage_root, monkeypatch) -> None:
    jane = login(client, sql, "jane@example.com")
    doc_id = upload(client, jane, PDF).json()[0]["id"]
    raw_path = sql("SELECT raw_path FROM documents WHERE id = :id", id=doc_id).scalar()

    assert raw_path.startswith("uploads/")
    monkeypatch.chdir(storage_root.parent)
    response = client.get(f"/api/documents/{doc_id}/download", headers=jane)
    assert response.status_code == 200
    assert response.content == PDF[1]


# a relative storage_root counts from backend/, not from the current folder
def test_relative_storage_root_is_inside_backend(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    settings = Settings(_env_file=None, storage_root="data")

    assert settings.storage_path == BACKEND_DIR / "data"
    absolute_root = tmp_path / "uploads"
    assert Settings(_env_file=None, storage_root=str(absolute_root)).storage_path == absolute_root


# delete


def test_owner_can_delete_and_file_is_removed(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    doc_id = upload(client, jane, PDF).json()[0]["id"]

    assert client.delete(f"/api/documents/{doc_id}", headers=jane).status_code == 204
    assert client.get(f"/api/documents/{doc_id}", headers=jane).status_code == 404
    assert not list(storage_root.rglob("*.pdf"))
    assert client.delete(f"/api/documents/{doc_id}", headers=jane).status_code == 404


# An imported record without an uploader belongs to no account.
def test_unowned_import_cannot_be_deleted(client, sql, storage_root, tmp_path_factory) -> None:
    original = tmp_path_factory.mktemp("sample-data") / "original.pdf"
    original.write_bytes(PDF[1])
    admin = login(client, sql, "admin@example.com", role="admin")
    employee_id = sql("INSERT INTO employees (full_name) VALUES ('Imported') RETURNING id").scalar()
    doc_id = sql(
        "INSERT INTO documents (employee_id, filename, title, raw_path, source_system)"
        " VALUES (:employee_id, 'original.pdf', 'original', :path, 'local import') RETURNING id",
        employee_id=employee_id,
        path=str(original),
    ).scalar()

    assert client.delete(f"/api/documents/{doc_id}", headers=admin).status_code == 403
    assert client.get(f"/api/documents/{doc_id}", headers=admin).status_code == 200
    assert original.exists()


# if the file can't be removed the row stays, so trying again works
def test_row_stays_if_file_cannot_be_deleted(client, sql, storage_root, monkeypatch) -> None:
    jane = login(client, sql, "jane@example.com")
    doc_id = upload(client, jane, PDF).json()[0]["id"]

    def broken_delete(path) -> None:
        raise OSError("file is locked")

    with monkeypatch.context() as patch:
        patch.setattr(storage, "delete", broken_delete)
        assert client.delete(f"/api/documents/{doc_id}", headers=jane).status_code == 500

    assert client.get(f"/api/documents/{doc_id}", headers=jane).status_code == 200
    assert client.delete(f"/api/documents/{doc_id}", headers=jane).status_code == 204
    assert not list(storage_root.rglob("*.pdf"))


def test_granted_user_cannot_delete(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    doc_id = upload(client, jane, PDF).json()[0]["id"]
    sql(
        "INSERT INTO document_access (document_id, user_id) "
        "SELECT :id, user_id FROM users WHERE email = 'bob@example.com'",
        id=doc_id,
    )

    assert client.delete(f"/api/documents/{doc_id}", headers=bob).status_code == 403


def test_stranger_gets_404_on_delete(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    doc_id = upload(client, jane, PDF).json()[0]["id"]

    assert client.delete(f"/api/documents/{doc_id}", headers=bob).status_code == 404


def test_admin_cannot_delete_another_users_upload(client, sql, storage_root) -> None:
    jane = login(client, sql, "jane@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    doc_id = upload(client, jane, PDF).json()[0]["id"]

    assert client.delete(f"/api/documents/{doc_id}", headers=admin).status_code == 403
    assert client.get(f"/api/documents/{doc_id}/download", headers=jane).content == PDF[1]


def test_own_upload_filter_excludes_other_users_even_for_admin(client, sql, storage_root):
    jane = login(client, sql, "jane@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    jane_doc = upload(client, jane, PDF).json()[0]
    admin_doc = upload(client, admin, ("notes.txt", b"admin notes", "text/plain")).json()[0]
    sql("UPDATE documents SET confidentiality = 'public' WHERE id = :id", id=admin_doc["id"])
    jane_uploads = client.get("/api/documents?uploaded_by=me", headers=jane).json()
    admin_uploads = client.get("/api/documents?uploaded_by=me", headers=admin).json()
    assert {doc["id"] for doc in jane_uploads} == {jane_doc["id"]}
    assert {doc["id"] for doc in admin_uploads} == {admin_doc["id"]}
    assert client.get("/api/documents?uploaded_by=someone", headers=jane).status_code == 422


@pytest.mark.parametrize("role", ["admin", "user"])
def test_delete_denies_visible_nonowned_record_before_mutation(role):
    user = User(user_id=uuid4(), role=role)
    document = Document(uploaded_by=uuid4(), employee=Employee(user_id=user.user_id))
    db = AsyncMock(spec=AsyncSession)
    db.scalar.return_value = document
    rebuild_trees = Mock()
    with pytest.raises(HTTPException) as denied:
        asyncio.run(delete_document(1, user, db, Mock(spec=Settings), rebuild_trees))
    assert denied.value.status_code == 403
    db.delete.assert_not_called()
    db.execute.assert_not_called()  # nor its summaries
    db.commit.assert_not_called()
    rebuild_trees.assert_not_called()  # and no tree rebuilds
