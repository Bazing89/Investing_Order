"""Roles, the admin page and the access log: who can change roles and document access, what
each role sees, and how an access change pauses a live persona and lets it answer again."""

import asyncio
import sys

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.scripts.make_admin import NoSuchAccount, make_admin
from app.services.access_changes import UNAVAILABLE
from tests.conftest import TEST_URL
from tests.test_chats import add_employee, user_id
from tests.test_documents import PDF, login, storage_root, upload  # noqa: F401 (fixture)
from tests.test_personas import add_doc


def add_persona(
    sql, name: str, *, owner=None, kind="individual", visibility="private", sources=()
) -> int:
    """A published persona whose live version was built from these documents."""
    persona = sql(
        "INSERT INTO personas (name, owner_id, kind, visibility) VALUES (:n, :o, :k, :v)"
        " RETURNING id",
        n=name,
        o=owner,
        k=kind,
        v=visibility,
    ).scalar_one()
    revision = sql(
        "INSERT INTO persona_revisions"
        " (persona_id, number, status, profile, source_document_ids, submitted_at, reviewed_at)"
        " VALUES (:p, 1, 'approved', '## Who this is', :s, now(), now()) RETURNING id",
        p=persona,
        s=list(sources),
    ).scalar_one()
    sql(
        "UPDATE personas SET published_revision_id = :r, published_at = now() WHERE id = :p",
        r=revision,
        p=persona,
    )
    for document in sources:
        sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=document)
    return persona


def grant_persona(sql, persona: int, user) -> None:
    sql("INSERT INTO persona_grants (persona_id, user_id) VALUES (:p, :u)", p=persona, u=user)


def log(client, admin) -> list[tuple[str, str]]:
    entries = client.get("/api/admin/log", headers=admin).json()["items"]
    return [(e["action"], e["summary"]) for e in reversed(entries)]


def ask(client, headers, persona: int):
    question = {"role": "user", "content": "Why piles?"}
    return client.post(
        "/api/chat", headers=headers, json={"messages": [question], "persona_id": persona}
    )


# ----roles----


def test_new_accounts_are_regular_users(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    assert client.get("/api/users/me", headers=jane).json()["role"] == "user"


@pytest.mark.parametrize("role", ["user", "executive"])
def test_the_admin_routes_are_for_admins_only(client, sql, role) -> None:
    someone = login(client, sql, "someone@example.com", role=role)
    other = user_id(sql, "someone@example.com")
    calls = [
        ("GET", "/api/admin/users"),
        ("PUT", f"/api/admin/users/{other}/role"),
        ("PUT", f"/api/admin/users/{other}/account"),
        ("GET", f"/api/admin/users/{other}/access"),
        ("GET", "/api/admin/documents"),
        ("GET", "/api/admin/documents/1/access"),
        ("PUT", "/api/admin/documents/1/access"),
        ("DELETE", f"/api/admin/documents/1/access/{other}"),
        ("GET", "/api/admin/personas"),
        ("GET", "/api/admin/personas/1/blockers"),
        ("POST", "/api/admin/personas/1/grant-sources"),
        ("GET", "/api/admin/log"),
    ]
    for method, path in calls:
        body = {"user_ids": []}
        if path.endswith("/role"):
            body = {"role": "admin"}
        elif path.endswith("/account"):
            body = {"active": False}
        response = client.request(
            method, path, headers=someone, json=body if method == "PUT" else None
        )
        assert (method, path, response.status_code) == (method, path, 403)
    assert sql("SELECT role FROM users").scalar_one() == role


def test_an_admin_changes_roles_and_it_is_logged(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    login(client, sql, "bob@example.com")
    bob = user_id(sql, "bob@example.com")

    response = client.put(f"/api/admin/users/{bob}/role", headers=admin, json={"role": "executive"})

    assert response.status_code == 200
    assert response.json()["role"] == "executive"
    listed = client.get("/api/admin/users?q=bob", headers=admin).json()
    assert [(u["email"], u["role"]) for u in listed["items"]] == [("bob@example.com", "executive")]
    assert log(client, admin) == [("role.changed", "Changed Bob's role from user to executive")]
    # the same role again changes nothing and logs nothing
    client.put(f"/api/admin/users/{bob}/role", headers=admin, json={"role": "executive"})
    assert len(log(client, admin)) == 1
    bad = client.put(f"/api/admin/users/{bob}/role", headers=admin, json={"role": "owner"})
    assert bad.status_code == 422


def test_the_last_admin_cant_step_down(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    me = user_id(sql, "admin@example.com")

    alone = client.put(f"/api/admin/users/{me}/role", headers=admin, json={"role": "user"})
    assert alone.status_code == 409
    assert "only admin" in alone.json()["detail"]

    login(client, sql, "second@example.com", role="admin")
    stepped_down = client.put(f"/api/admin/users/{me}/role", headers=admin, json={"role": "user"})
    assert stepped_down.status_code == 200
    # no longer an admin, so the admin page is closed to them
    assert client.get("/api/admin/log", headers=admin).status_code == 403


def test_the_command_makes_the_first_admin(client, sql) -> None:
    login(client, sql, "first@example.com")
    engine = create_async_engine(TEST_URL, poolclass=NullPool)
    sessions = async_sessionmaker(engine, autoflush=False, expire_on_commit=False)
    loop = {"loop_factory": asyncio.SelectorEventLoop} if sys.platform == "win32" else {}

    assert asyncio.run(make_admin("First@Example.com", sessions), **loop) == (
        "first@example.com is now an admin"
    )
    assert asyncio.run(make_admin("first@example.com", sessions), **loop) == (
        "first@example.com is already an admin"
    )
    with pytest.raises(NoSuchAccount):
        asyncio.run(make_admin("nobody@example.com", sessions), **loop)

    assert sql("SELECT role FROM users").scalar_one() == "admin"
    assert sql("SELECT actor, action, summary FROM access_log").one() == (
        "Command line",
        "role.changed",
        "Changed First's role from user to admin",
    )


# ----documents----


@pytest.mark.usefixtures("storage_root")
def test_an_admin_gives_and_takes_back_access_to_a_document(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    bob_id = user_id(sql, "bob@example.com")
    doc = upload(client, jane, PDF).json()[0]["id"]
    assert client.get(f"/api/documents/{doc}", headers=bob).status_code == 404

    given = client.put(
        f"/api/admin/documents/{doc}/access", headers=admin, json={"user_ids": [str(bob_id)]}
    )

    assert given.status_code == 200
    assert [(u["email"], u["granted_by"]) for u in given.json()["users"]] == [
        ("bob@example.com", "Admin")
    ]
    assert client.get(f"/api/documents/{doc}", headers=bob).status_code == 200
    access = client.get(f"/api/admin/users/{bob_id}/access", headers=admin).json()
    assert [(d["id"], d["granted_by"]) for d in access["documents"]] == [(doc, "Admin")]
    listed = client.get("/api/admin/documents?q=report", headers=admin).json()
    assert [(d["id"], d["grant_count"], d["uploader"]["email"]) for d in listed["items"]] == [
        (doc, 1, "jane@example.com")
    ]

    taken = client.delete(f"/api/admin/documents/{doc}/access/{bob_id}", headers=admin)

    assert taken.json()["users"] == []
    assert client.get(f"/api/documents/{doc}", headers=bob).status_code == 404
    assert log(client, admin) == [
        ("document.granted", "Gave Bob access to report"),
        ("document.revoked", "Took away Bob's access to report"),
    ]


def test_grants_older_than_the_admin_page_have_no_date(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    login(client, sql, "bob@example.com")
    bob = user_id(sql, "bob@example.com")
    doc = add_doc(sql, add_employee(sql, "Jane"), confidentiality="private")
    # what the migration leaves for a grant made before it: nobody knows who or when
    sql(
        "INSERT INTO document_access (document_id, user_id, created_at) VALUES (:d, :u, NULL)",
        d=doc,
        u=bob,
    )

    access = client.get(f"/api/admin/documents/{doc}/access", headers=admin).json()
    assert [(u["granted_at"], u["granted_by"]) for u in access["users"]] == [(None, None)]
    mine = client.get(f"/api/admin/users/{bob}/access", headers=admin).json()
    assert [d["granted_at"] for d in mine["documents"]] == [None]


@pytest.mark.usefixtures("storage_root")
def test_a_grant_to_someone_who_doesnt_exist_is_a_404(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    doc = upload(client, jane, PDF).json()[0]["id"]
    nobody = "00000000-0000-0000-0000-000000000001"

    response = client.put(
        f"/api/admin/documents/{doc}/access", headers=admin, json={"user_ids": [nobody]}
    )

    assert response.status_code == 404
    assert sql("SELECT count(*) FROM document_access").scalar_one() == 0
    missing = client.put("/api/admin/documents/999999/access", headers=admin, json={"user_ids": []})
    assert missing.status_code == 404


@pytest.mark.usefixtures("storage_root")
def test_who_can_make_a_document_public(client, sql) -> None:
    boss = login(client, sql, "boss@example.com", role="executive")
    jane = login(client, sql, "jane@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    bob = login(client, sql, "bob@example.com")
    boss_doc = upload(client, boss, PDF).json()[0]["id"]
    jane_doc = upload(client, jane, PDF).json()[0]["id"]
    public = {"confidentiality": "public"}

    # an executive changes their own uploads
    response = client.patch(f"/api/documents/{boss_doc}", headers=boss, json=public)
    assert response.status_code == 200
    assert response.json()["confidentiality"] == "public"
    assert client.get(f"/api/documents/{boss_doc}", headers=bob).status_code == 200
    # a regular user can't, not even for their own
    assert client.patch(f"/api/documents/{jane_doc}", headers=jane, json=public).status_code == 403
    # an executive can't change someone else's, and can't even see this one
    assert client.patch(f"/api/documents/{jane_doc}", headers=boss, json=public).status_code == 404
    # an admin changes any document
    assert client.patch(f"/api/documents/{jane_doc}", headers=admin, json=public).status_code == 200
    bad = client.patch(f"/api/documents/{jane_doc}", headers=admin, json={"confidentiality": "x"})
    assert bad.status_code == 422

    assert log(client, admin) == [
        ("document.visibility", "Made report public"),
        ("document.visibility", "Made report public"),
    ]


# ----personas----


def test_regular_users_see_the_team_personas_shared_with_everyone(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="executive")
    team = add_persona(sql, "Geotechnical team", kind="team", visibility="public")
    add_persona(sql, "Sam", visibility="public")
    granted = add_persona(sql, "Ana", visibility="private")
    grant_persona(sql, granted, user_id(sql, "jane@example.com"))

    def names(headers):
        return [p["name"] for p in client.get("/api/personas", headers=headers).json()]

    # someone's individual persona needs a grant for a regular user, even shared with everyone
    assert names(jane) == ["Ana", "Geotechnical team"]
    assert names(boss) == ["Geotechnical team", "Sam"]
    assert client.get(f"/api/personas/{team}", headers=jane).status_code == 200


def test_only_admins_create_additional_personas(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="executive")
    admin = login(client, sql, "admin@example.com", role="admin")
    body = {"name": "Coastal team", "kind": "team"}

    refused = client.post("/api/personas", headers=jane, json=body)
    assert refused.status_code == 403
    assert "Only admins" in refused.json()["detail"]
    assert client.post("/api/personas", headers=boss, json=body).status_code == 403
    assert client.post("/api/personas", headers=admin, json=body).status_code == 201
    assert client.post("/api/personas", headers=admin, json={"name": "Another"}).status_code == 201


def test_an_access_change_pauses_the_persona_until_its_fixed(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    owner = login(client, sql, "owner@example.com")
    bob = login(client, sql, "bob@example.com")
    owner_id, bob_id = user_id(sql, "owner@example.com"), user_id(sql, "bob@example.com")
    jane = add_employee(sql, "Jane")
    doc = add_doc(sql, jane, confidentiality="private")
    for person in (owner_id, bob_id):
        sql("INSERT INTO document_access (document_id, user_id) VALUES (:d, :u)", d=doc, u=person)
    persona = add_persona(sql, "Jane", owner=owner_id, sources=[doc])
    grant_persona(sql, persona, bob_id)

    # bob loses access to a source of a persona he can see: allowed, and the persona pauses
    response = client.delete(f"/api/admin/documents/{doc}/access/{bob_id}", headers=admin)

    assert response.status_code == 200
    listed = client.get("/api/personas", headers=owner).json()
    assert [(p["name"], p["published"], p["paused"]) for p in listed] == [("Jane", True, True)]
    refused = ask(client, owner, persona)
    assert (refused.status_code, refused.json()["detail"]) == (409, UNAVAILABLE)
    # bob still sees it, but not the profile built from what he can't open
    assert client.get(f"/api/personas/{persona}", headers=bob).json()["profile"] is None
    assert client.get(f"/api/personas/{persona}", headers=owner).json()["profile"]

    # giving it back fixes it, and it answers again by itself
    client.put(
        f"/api/admin/documents/{doc}/access",
        headers=admin,
        json={"user_ids": [str(owner_id), str(bob_id)]},
    )

    assert client.get(f"/api/personas/{persona}", headers=bob).json()["paused"] is False
    assert [action for action, _ in log(client, admin)] == [
        "document.revoked",
        "persona.paused",
        "document.granted",
        "persona.resumed",
    ]


def test_making_a_source_private_pauses_a_persona_shared_with_everyone(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    jane = login(client, sql, "jane@example.com")
    employee = add_employee(sql, "Ana")
    doc = add_doc(sql, employee, confidentiality="public")
    team = add_persona(sql, "Geotechnical team", kind="team", visibility="public", sources=[doc])

    client.patch(f"/api/documents/{doc}", headers=admin, json={"confidentiality": "private"})

    refused = ask(client, jane, team)
    assert (refused.status_code, refused.json()["detail"]) == (409, UNAVAILABLE)
    assert sql("SELECT paused_at IS NOT NULL FROM personas").scalar_one()

    # public again: it answers by itself
    client.patch(f"/api/documents/{doc}", headers=admin, json={"confidentiality": "public"})
    assert sql("SELECT paused_at FROM personas").scalar_one() is None


def test_taking_away_an_admin_role_can_pause_their_persona(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    login(client, sql, "lead@example.com", role="admin")
    lead = user_id(sql, "lead@example.com")
    employee = add_employee(sql, "Ana")
    doc = add_doc(sql, employee, confidentiality="private")
    # built from a private document only admins can open, for its admin owner
    add_persona(sql, "Ana", owner=lead, sources=[doc])

    client.put(f"/api/admin/users/{lead}/role", headers=admin, json={"role": "executive"})
    assert sql("SELECT paused_at IS NOT NULL FROM personas").scalar_one()

    client.put(f"/api/admin/users/{lead}/role", headers=admin, json={"role": "admin"})
    assert sql("SELECT paused_at FROM personas").scalar_one() is None


@pytest.mark.usefixtures("storage_root")
def test_a_deleted_source_never_pauses_a_persona(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    owner = login(client, sql, "owner@example.com")
    bob = login(client, sql, "bob@example.com")
    login(client, sql, "carol@example.com")
    owner_id, bob_id = user_id(sql, "owner@example.com"), user_id(sql, "bob@example.com")
    carol_id = user_id(sql, "carol@example.com")
    kept = add_doc(sql, add_employee(sql, "Jane"), confidentiality="private")
    deleted = upload(client, owner, PDF).json()[0]["id"]
    for doc in (kept, deleted):
        sql("INSERT INTO document_access (document_id, user_id) VALUES (:d, :u)", d=doc, u=bob_id)
    sql("INSERT INTO document_access (document_id, user_id) VALUES (:d, :u)", d=kept, u=owner_id)
    persona = add_persona(sql, "Jane", owner=owner_id, sources=[kept, deleted])
    grant_persona(sql, persona, bob_id)

    assert client.delete(f"/api/documents/{deleted}", headers=owner).status_code == 204
    # an access change that has nothing to do with it rechecks the persona
    client.put(
        f"/api/admin/documents/{kept}/access",
        headers=admin,
        json={"user_ids": [str(owner_id), str(bob_id), str(carol_id)]},
    )
    client.delete(f"/api/admin/documents/{kept}/access/{carol_id}", headers=admin)

    assert sql("SELECT paused_at FROM personas").scalar_one() is None
    seen = client.get(f"/api/personas/{persona}", headers=bob).json()
    assert (seen["paused"], bool(seen["profile"])) == (False, True)
    blockers = client.get(f"/api/admin/personas/{persona}/blockers", headers=admin).json()
    assert blockers["documents"] == []


@pytest.mark.usefixtures("storage_root")
def test_deleting_the_source_someone_couldnt_open_lets_the_persona_answer(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    owner = login(client, sql, "owner@example.com")
    login(client, sql, "bob@example.com")
    owner_id, bob_id = user_id(sql, "owner@example.com"), user_id(sql, "bob@example.com")
    doc = upload(client, owner, PDF).json()[0]["id"]
    persona = add_persona(sql, "Jane", owner=owner_id, sources=[doc])
    grant_persona(sql, persona, bob_id)
    sql("UPDATE personas SET paused_at = now()")  # bob can't open the owner's private upload

    assert client.delete(f"/api/documents/{doc}", headers=owner).status_code == 204

    assert sql("SELECT paused_at FROM personas").scalar_one() is None
    assert log(client, admin)[-1][0] == "persona.resumed"


def test_publishing_again_clears_the_pause(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    employee = add_employee(sql, "Ana")
    doc = add_doc(sql, employee, confidentiality="public")
    persona = add_persona(sql, "Ana", kind="team", visibility="public", sources=[doc])
    sql("UPDATE persona_revisions SET reviewed_by = :u", u=user_id(sql, "admin@example.com"))
    sql("UPDATE personas SET paused_at = now()")

    response = client.post(f"/api/personas/{persona}/publish", headers=admin)

    assert response.status_code == 200
    assert response.json()["paused"] is False
    assert [action for action, _ in log(client, admin)] == ["persona.resumed"]


def test_sharing_changes_are_logged(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    login(client, sql, "bob@example.com")
    bob = user_id(sql, "bob@example.com")
    persona = add_persona(sql, "Coastal team", kind="team")

    client.put(
        f"/api/personas/{persona}/sharing",
        headers=admin,
        json={"availability": "named", "user_ids": [str(bob)]},
    )
    client.put(f"/api/personas/{persona}/sharing", headers=admin, json={"availability": "everyone"})

    entries = client.get("/api/admin/log", headers=admin).json()["items"]
    assert [(e["summary"], e["details"]["added"], e["details"]["removed"]) for e in entries] == [
        ("Shared Coastal team with everyone", [], ["bob@example.com"]),
        ("Shared Coastal team with named colleagues", ["bob@example.com"], []),
    ]


def test_the_log_pages_newest_first(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    login(client, sql, "bob@example.com")
    bob = user_id(sql, "bob@example.com")
    for role in ("executive", "user", "executive"):
        client.put(f"/api/admin/users/{bob}/role", headers=admin, json={"role": role})

    first = client.get("/api/admin/log?limit=2", headers=admin).json()
    rest = client.get(f"/api/admin/log?limit=2&before={first['next_before']}", headers=admin)

    assert [e["details"]["to"] for e in first["items"]] == ["executive", "user"]
    assert [e["details"]["to"] for e in rest.json()["items"]] == ["executive"]
    assert rest.json()["next_before"] is None


# ----the personas tab----


def test_the_personas_tab_lists_every_persona(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    login(client, sql, "owner@example.com")
    owner = user_id(sql, "owner@example.com")
    named = add_persona(sql, "Ana", owner=owner)
    grant_persona(sql, named, owner)
    team = add_persona(sql, "Coastal team", kind="team", visibility="public")
    sql("INSERT INTO persona_contributors VALUES (:p, :e)", p=team, e=add_employee(sql, "Sam"))
    sql("UPDATE personas SET paused_at = now() WHERE id = :p", p=team)

    listed = client.get("/api/admin/personas", headers=admin).json()

    assert listed["total"] == 2
    assert [
        (p["name"], p["availability"], p["grant_count"], p["paused"], p["contributors"])
        for p in listed["items"]
    ] == [("Ana", "named", 1, False, []), ("Coastal team", "everyone", 0, True, ["Sam"])]
    assert listed["items"][0]["owner"]["email"] == "owner@example.com"
    found = client.get("/api/admin/personas?q=owner@", headers=admin).json()["items"]
    assert [p["name"] for p in found] == ["Ana"]


def test_grant_all_gives_the_audience_the_sources_it_cant_open(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    login(client, sql, "owner@example.com")
    login(client, sql, "bob@example.com")
    owner, bob = user_id(sql, "owner@example.com"), user_id(sql, "bob@example.com")
    doc = add_doc(sql, add_employee(sql, "Jane"), confidentiality="private")
    sql("INSERT INTO document_access (document_id, user_id) VALUES (:d, :u)", d=doc, u=owner)
    persona = add_persona(sql, "Jane", owner=owner, sources=[doc])
    grant_persona(sql, persona, bob)
    sql("UPDATE personas SET paused_at = now()")

    blockers = client.get(f"/api/admin/personas/{persona}/blockers", headers=admin).json()
    assert blockers["everyone"] is False
    assert [(d["id"], [u["email"] for u in d["missing"]]) for d in blockers["documents"]] == [
        (doc, ["bob@example.com"])
    ]

    fixed = client.post(f"/api/admin/personas/{persona}/grant-sources", headers=admin)

    assert fixed.status_code == 200
    assert fixed.json()["documents"] == []
    assert sql("SELECT paused_at FROM personas").scalar_one() is None
    assert log(client, admin) == [
        ("document.granted", "Gave Bob access to Notes"),
        (
            "persona.resumed",
            "Jane is answering again: everyone who can see it can open its sources",
        ),
    ]


def test_sharing_with_someone_who_cant_open_a_source_says_what_to_grant(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    owner = login(client, sql, "owner@example.com")
    login(client, sql, "bob@example.com")
    owner_id, bob = user_id(sql, "owner@example.com"), user_id(sql, "bob@example.com")
    doc = add_doc(sql, add_employee(sql, "Jane"), confidentiality="private")
    sql("INSERT INTO document_access (document_id, user_id) VALUES (:d, :u)", d=doc, u=owner_id)
    persona = add_persona(sql, "Jane", owner=owner_id, sources=[doc])
    body = {"availability": "named", "user_ids": [str(bob)]}

    refused = client.put(f"/api/personas/{persona}/sharing", headers=admin, json=body)

    assert refused.status_code == 409
    detail = refused.json()["detail"]
    assert detail["message"].startswith("The persona uses sources its new audience cannot open")
    assert [
        (d["id"], [u["email"] for u in d["missing"]]) for d in detail["blockers"]["documents"]
    ] == [(doc, ["bob@example.com"])]
    # its owner can't grant documents, and the list could name ones they can't open
    by_owner = client.put(f"/api/personas/{persona}/sharing", headers=owner, json=body)
    assert by_owner.status_code == 409
    assert isinstance(by_owner.json()["detail"], str)
    assert sql("SELECT count(*) FROM persona_grants").scalar_one() == 0

    # the admin page's "Grant these and share": both in one save
    fixed = client.post(f"/api/admin/personas/{persona}/grant-sources", headers=admin, json=body)

    assert fixed.status_code == 200
    assert fixed.json()["documents"] == []
    sharing = client.get(f"/api/personas/{persona}/sharing", headers=admin).json()
    assert [u["email"] for u in sharing["users"]] == ["bob@example.com"]
    assert sql("SELECT paused_at FROM personas").scalar_one() is None
    assert [action for action, _ in log(client, admin)] == ["document.granted", "persona.sharing"]
    # and sharing it that way again is fine now
    again = client.put(f"/api/personas/{persona}/sharing", headers=admin, json=body)
    assert again.status_code == 200


def test_grant_and_share_with_everyone_needs_public_sources(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    doc = add_doc(sql, add_employee(sql, "Ana"), confidentiality="private")
    team = add_persona(sql, "Coastal team", kind="team", sources=[doc])

    refused = client.post(
        f"/api/admin/personas/{team}/grant-sources",
        headers=admin,
        json={"availability": "everyone"},
    )

    assert refused.status_code == 409
    assert sql("SELECT visibility FROM personas").scalar_one() == "private"


def test_a_persona_shared_with_everyone_needs_public_sources(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    doc = add_doc(sql, add_employee(sql, "Ana"), confidentiality="private")
    team = add_persona(sql, "Coastal team", kind="team", visibility="public", sources=[doc])

    blockers = client.get(f"/api/admin/personas/{team}/blockers", headers=admin).json()
    assert blockers["everyone"] is True
    assert [(d["id"], d["missing"]) for d in blockers["documents"]] == [(doc, [])]
    refused = client.post(f"/api/admin/personas/{team}/grant-sources", headers=admin)
    assert refused.status_code == 409
    assert sql("SELECT count(*) FROM document_access").scalar_one() == 0

    client.patch(f"/api/documents/{doc}", headers=admin, json={"confidentiality": "public"})
    after = client.get(f"/api/admin/personas/{team}/blockers", headers=admin).json()
    assert after["documents"] == []
    assert client.get("/api/admin/personas/999999/blockers", headers=admin).status_code == 404
