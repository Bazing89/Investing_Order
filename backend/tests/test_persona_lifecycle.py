"""Creating, editing, reviewing, publishing and deleting personas (LAN-86)."""

import threading
import time
import uuid
from datetime import datetime

import pytest
from psycopg.errors import LockNotAvailable
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import NullPool

import app.api.routes.personas as routes
from app.services import persona_access
from tests.test_chats import add_employee, ask, count, user_id
from tests.test_documents import PDF, login, storage_root, upload  # noqa: F401 (fixture)
from tests.test_personas import add_doc, add_persona, at_once, names, record_searches


# an employee profile that belongs to this login, so they're one of the people behind a persona
def linked_profile(sql, email: str, name: str) -> int:
    employee = add_employee(sql, name)
    sql("UPDATE employees SET user_id = :u WHERE id = :e", u=user_id(sql, email), e=employee)
    return employee


def create(client, headers, **body):
    return client.post("/api/personas", headers=headers, json={"name": "Ana", **body})


def step(client, headers, persona: int, action: str, **body):
    return client.post(f"/api/personas/{persona}/{action}", headers=headers, json=body)


# what a reviewer's page holds for version `number`: its updated_at from GET /revisions
# (a made up one when they can't see the revisions, so the request itself gets refused)
def seen_at(client, headers, persona: int, number: int) -> str:
    shown = client.get(f"/api/personas/{persona}/revisions", headers=headers)
    versions = shown.json() if shown.status_code == 200 else []
    return next(
        (v["updated_at"] for v in versions if v["number"] == number), "2000-01-01T00:00:00Z"
    )


# a reviewer approves or rejects version `number`, as their page shows it
def review(client, headers, persona: int, action: str, number: int = 1, seen=None, **body):
    seen = seen or seen_at(client, headers, persona, number)
    return step(client, headers, persona, f"draft/{action}", number=number, updated_at=seen, **body)


def revisions(client, headers, persona: int) -> list[tuple]:
    response = client.get(f"/api/personas/{persona}/revisions", headers=headers)
    assert response.status_code == 200
    return [(r["number"], r["status"], r["profile"]) for r in response.json()]


def profile(client, headers, persona: int) -> str | None:
    return client.get(f"/api/personas/{persona}", headers=headers).json()["profile"]


# jane (say, from hr) owns an unpublished public persona of bob, so bob reviews it. seeded in
# the database, since only admins can make a persona of someone else through the api.
# returns (jane, bob, persona)
def persona_of_bob(client, sql, text: str = "Geotech lead, 20 years of soft clay."):
    jane = login(client, sql, "jane@example.com", role="executive")
    bob = login(client, sql, "bob@example.com")
    bob_profile = linked_profile(sql, "bob@example.com", "Bob")
    persona = add_persona(
        sql,
        "Ana",
        user_id(sql, "jane@example.com"),
        published=False,
        contributors=[bob_profile],
    )
    sql(
        "INSERT INTO persona_revisions (persona_id, number, profile) VALUES (:p, 1, :t)",
        p=persona,
        t=text,
    )
    return jane, bob, persona


def existing_persona_of_jane(client, sql, headers, **body):
    """Seed an existing persona for owner-permission tests; only admins create new ones now."""
    persona = add_persona(
        sql,
        body.get("name", "Ana"),
        user_id(sql, "jane@example.com"),
        published=False,
        visibility=body.get("visibility", "private"),
        kind=body.get("kind", "individual"),
        contributors=body.get("contributor_ids", []),
        sources=body.get("source_ids", []),
    )
    sql("UPDATE personas SET description = :d WHERE id = :p", d=body.get("description"), p=persona)
    sql(
        "INSERT INTO persona_revisions (persona_id, number, profile) VALUES (:p, 1, :t)",
        p=persona,
        t=body.get("profile", ""),
    )
    return client.get(f"/api/personas/{persona}", headers=headers)


# creating


def test_creating_a_persona_starts_a_private_draft(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="admin")
    bob = login(client, sql, "bob@example.com")
    jane_profile = linked_profile(sql, "jane@example.com", "Jane")

    response = create(client, jane, contributor_ids=[jane_profile], profile="Geotech lead.")
    assert response.status_code == 201
    persona = response.json()
    assert (persona["visibility"], persona["published"], persona["profile"]) == (
        "private",
        False,
        None,
    )
    # her own persona: she manages it and, as the person behind it, reviews it too
    assert (persona["can_manage"], persona["can_review"]) == (True, True)
    assert revisions(client, jane, persona["id"]) == [(1, "draft", "Geotech lead.")]
    owner = sql("SELECT owner_id FROM personas").scalar_one()
    assert owner == user_id(sql, "jane@example.com")
    # a draft is invisible to colleagues
    assert names(client, bob) == []


def test_creating_checks_what_you_send(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    admin = login(client, sql, "admin@example.com", role="admin")
    ana, sam = add_employee(sql, "Ana"), add_employee(sql, "Sam")
    someone_elses = add_doc(sql, sam, "private")

    # blank names (also ones made only of control characters) are a 422 not a 500, and so are
    # names hiding control or invisible characters: a zero-width space, a right-to-left override
    # and names with no letter or digit, like a blank braille pattern or a lone accent
    for bad in (
        "   ",
        "\x1c",
        "\x1f \t",
        "\x01",
        "\u200b",
        "Bob\u202e",
        "\u2800",
        "\u0301",
        "\u17b4",
    ):
        assert create(client, jane, name=bad).status_code == 422
    assert create(client, jane, profile="bad \x00 text").status_code == 422
    # Nonadmins cannot create additional personas, even with document ids.
    response = create(client, jane, source_ids=[someone_elses])
    assert (response.status_code, response.json()) == (
        403,
        {
            "detail": "Only admins can create additional personas. "
            "Build your personal persona through your interview."
        },
    )
    response = create(client, admin, contributor_ids=[ana, sam])
    assert (response.status_code, response.json()["detail"]) == (
        422,
        "An individual persona has one contributor",
    )
    assert create(client, admin, contributor_ids=[999999]).json() == {
        "detail": "Employee not found"
    }
    assert count(sql, "personas") == 0
    # a team persona can have several
    assert create(client, admin, kind="team", contributor_ids=[ana, sam]).status_code == 201
    # the 200 character limit counts the name after extra spaces are collapsed
    assert create(client, admin, name="A" + " " * 300 + "B").json()["name"] == "A B"
    assert create(client, jane, name="x" * 201).status_code == 422


def test_only_admins_build_a_persona_of_someone_else(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    admin = login(client, sql, "admin@example.com", role="admin")
    jane_profile = linked_profile(sql, "jane@example.com", "Jane")
    secret = add_employee(sql, "Secret Person")

    # Creation is refused before looking up another person's profile.
    response = create(client, jane, contributor_ids=[secret])
    assert response.status_code == 403
    mine = existing_persona_of_jane(client, sql, jane, contributor_ids=[jane_profile]).json()["id"]
    assert client.patch(
        f"/api/personas/{mine}", headers=jane, json={"contributor_ids": [jane_profile, secret]}
    ).json() == {"detail": "Employee not found"}
    assert create(client, admin, contributor_ids=[secret]).status_code == 201

    # someone hr already added stays editable for jane: sending the list back as it is works
    sam, other = add_employee(sql, "Sam"), add_employee(sql, "Other")
    team = {"kind": "team", "contributor_ids": [jane_profile, sam]}
    assert client.patch(f"/api/personas/{mine}", headers=admin, json=team).status_code == 200
    assert client.patch(f"/api/personas/{mine}", headers=jane, json=team).status_code == 200
    adding = {"contributor_ids": [jane_profile, sam, other]}
    assert client.patch(f"/api/personas/{mine}", headers=jane, json=adding).status_code == 404


def test_an_owner_cannot_sign_off_a_persona_of_someone_else_by_joining_it(client, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "v1")
    jane_profile = linked_profile(sql, "jane@example.com", "Jane")
    bob_profile = sql("SELECT employee_id FROM persona_contributors").scalar_one()
    joined = {"kind": "team", "contributor_ids": [bob_profile, jane_profile]}
    assert client.patch(f"/api/personas/{persona}", headers=jane, json=joined).status_code == 200
    step(client, jane, persona, "draft/submit")

    # jane is behind it now too, but she owns a persona of bob, so bob still has to sign off
    assert client.get(f"/api/personas/{persona}", headers=jane).json()["can_review"] is False
    assert review(client, jane, persona, "approve").status_code == 403
    assert review(client, bob, persona, "approve").status_code == 200


# review and publishing


def test_the_reviewed_profile_is_what_gets_published(client, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "v1")
    carol = login(client, sql, "carol@example.com")

    assert step(client, jane, persona, "draft/submit").json()["status"] == "in_review"
    approved = review(client, bob, persona, "approve", note="Sounds like me").json()
    assert (approved["status"], approved["review_note"]) == ("approved", "Sounds like me")
    reviewer = sql("SELECT reviewed_by FROM persona_revisions").scalar_one()
    assert reviewer == user_id(sql, "bob@example.com")
    # bob signs off, but publishing is the owner's call
    assert step(client, bob, persona, "publish").status_code == 403
    published = step(client, jane, persona, "publish").json()
    assert (published["published"], published["profile"]) == (True, "v1")
    assert names(client, carol) == ["Ana"]
    assert profile(client, carol, persona) == "v1"
    # the directory leaves profiles out, only the persona itself has it
    assert "profile" not in client.get("/api/personas", headers=carol).json()[0]


def test_going_public_needs_a_version_built_for_everyone(client, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "v1")
    # built from bob's private notes, which jane can open too
    bob_profile = sql("SELECT employee_id FROM persona_contributors").scalar_one()
    notes = add_doc(sql, bob_profile, "private")
    sql("INSERT INTO document_access VALUES (:d, :u)", d=notes, u=user_id(sql, "jane@example.com"))
    sql("UPDATE personas SET visibility = 'private'")
    sql("UPDATE persona_revisions SET source_document_ids = :d", d=[notes])
    step(client, jane, persona, "draft/submit")
    review(client, bob, persona, "approve")
    assert step(client, jane, persona, "publish").status_code == 200

    public = {"visibility": "public"}
    response = client.patch(f"/api/personas/{persona}", headers=jane, json=public)
    assert response.status_code == 409
    assert response.json()["detail"].startswith("The live version uses sources some of the")
    step(client, jane, persona, "unpublish")
    assert client.patch(f"/api/personas/{persona}", headers=jane, json=public).status_code == 200
    response = step(client, jane, persona, "publish")
    assert response.json()["detail"].startswith("It uses sources some of the people")
    # an edit by hand is still built from the notes: only a newly generated draft isn't
    v2 = client.put(f"/api/personas/{persona}/draft", headers=jane, json={"profile": "v2"})
    assert v2.json()["source_document_ids"] == [notes]


def test_a_published_persona_keeps_its_approved_profile_while_an_edit_is_pending(
    client, sql
) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "v1")
    carol = login(client, sql, "carol@example.com")
    step(client, jane, persona, "draft/submit")
    review(client, bob, persona, "approve")
    step(client, jane, persona, "publish")

    edited = client.put(f"/api/personas/{persona}/draft", headers=jane, json={"profile": "v2"})
    assert (edited.json()["number"], edited.json()["status"]) == (2, "draft")
    assert profile(client, carol, persona) == "v1"
    step(client, jane, persona, "draft/submit")
    review(client, bob, persona, "approve", number=2)
    assert profile(client, carol, persona) == "v1"  # approved isn't live until it's published

    step(client, jane, persona, "publish")
    assert profile(client, carol, persona) == "v2"
    assert revisions(client, jane, persona) == [(2, "approved", "v2"), (1, "approved", "v1")]


def test_only_the_people_behind_it_or_an_admin_review_it(client, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql)
    carol = login(client, sql, "carol@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    flags = {
        who: (p["can_manage"], p["can_review"])
        for who, headers in (("jane", jane), ("bob", bob), ("admin", admin))
        for p in [client.get(f"/api/personas/{persona}", headers=headers).json()]
    }
    assert flags == {"jane": (True, False), "bob": (False, True), "admin": (True, True)}
    # submitting is the owner's job, not the reviewer's
    assert step(client, bob, persona, "draft/submit").status_code == 403
    step(client, jane, persona, "draft/submit")

    # the owner can't approve or reject their own persona of someone else
    assert review(client, jane, persona, "approve").status_code == 403
    assert review(client, jane, persona, "reject", note="no").status_code == 403
    # carol can't even see the draft persona
    assert review(client, carol, persona, "approve").status_code == 404
    # an approve has to say which version it signs off: its number and its updated_at
    url, seen = f"/api/personas/{persona}/draft/approve", seen_at(client, admin, persona, 1)
    assert client.post(url, headers=admin).status_code == 422
    for body, missing in (({"number": 1}, "updated_at"), ({"updated_at": seen}, "number")):
        response = client.post(url, headers=admin, json=body)
        assert response.status_code == 422
        assert [e["loc"][-1] for e in response.json()["detail"]] == [missing]
    approve = review(client, admin, persona, "approve")
    assert (approve.status_code, approve.json()["status"]) == (200, "approved")

    step(client, jane, persona, "publish")
    # carol sees the published persona now, but not its drafts
    assert client.get(f"/api/personas/{persona}/revisions", headers=carol).status_code == 403
    assert revisions(client, bob, persona)[0][1] == "approved"


def test_a_rejection_needs_a_reason_and_the_next_edit_starts_a_new_draft(client, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "v1")
    step(client, jane, persona, "draft/submit")

    assert review(client, bob, persona, "reject").status_code == 422
    assert review(client, bob, persona, "reject", note="  ").status_code == 422
    rejected = review(client, bob, persona, "reject", note="Too vague about clay").json()
    assert (rejected["status"], rejected["review_note"]) == ("rejected", "Too vague about clay")

    edited = client.put(f"/api/personas/{persona}/draft", headers=jane, json={"profile": "v2"})
    assert edited.json()["number"] == 2
    assert revisions(client, jane, persona) == [(2, "draft", "v2"), (1, "rejected", "v1")]


def test_the_review_steps_happen_in_order(client, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "")
    draft = f"/api/personas/{persona}/draft"

    assert step(client, jane, persona, "publish").json() == {
        "detail": "Nothing has been approved yet"
    }
    assert review(client, bob, persona, "approve").status_code == 409
    assert step(client, jane, persona, "draft/submit").json() == {
        "detail": "Write the profile before sending it for review"
    }
    client.put(draft, headers=jane, json={"profile": "v1"})
    assert step(client, jane, persona, "draft/submit").status_code == 200
    # in review: no edits and no second submit until bob decides
    in_review = {"detail": "The draft is in review, wait for a decision"}
    assert client.put(draft, headers=jane, json={"profile": "v1b"}).json() == in_review
    assert step(client, jane, persona, "draft/submit").json() == in_review
    review(client, bob, persona, "approve")
    # approved and nothing open: there's no draft to submit until the next edit
    assert step(client, jane, persona, "draft/submit").status_code == 409
    assert step(client, jane, persona, "publish").status_code == 200
    assert step(client, jane, persona, "publish").json() == {
        "detail": "The newest approved version is already live"
    }


# editing, deleting, unpublishing


def test_only_the_owner_or_an_admin_changes_a_persona(client, sql) -> None:
    login(client, sql, "jane@example.com", role="executive")
    bob = login(client, sql, "bob@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    public = add_persona(sql, "Public", user_id(sql, "jane@example.com"))
    hidden = add_persona(sql, "Hidden", user_id(sql, "jane@example.com"), visibility="private")

    # bob sees the public one but it isn't his
    assert (
        client.patch(f"/api/personas/{public}", headers=bob, json={"name": "Mine"}).status_code
        == 403
    )
    assert client.delete(f"/api/personas/{public}", headers=bob).status_code == 403
    assert (
        client.put(f"/api/personas/{public}/draft", headers=bob, json={"profile": "x"}).status_code
        == 403
    )
    assert step(client, bob, public, "unpublish").status_code == 403
    # one he can't see is a 404 everywhere, like a missing one
    assert (
        client.patch(f"/api/personas/{hidden}", headers=bob, json={"name": "Mine"}).status_code
        == 404
    )
    assert client.delete(f"/api/personas/{hidden}", headers=bob).status_code == 404
    assert client.get(f"/api/personas/{hidden}/revisions", headers=bob).status_code == 404
    assert step(client, bob, hidden, "publish").status_code == 404
    # an id too big for the database is a 422, not a 500
    assert client.get(f"/api/personas/{2**63}", headers=bob).status_code == 422
    assert client.delete(f"/api/personas/{2**63}", headers=admin).status_code == 422
    assert (
        client.patch(f"/api/personas/{public}", headers=admin, json={"name": "Renamed"}).status_code
        == 200
    )


def test_editing_changes_only_what_you_send(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    admin = login(client, sql, "admin@example.com", role="admin")
    ana, sam = add_employee(sql, "Ana"), add_employee(sql, "Sam")
    first, second = add_doc(sql, ana), add_doc(sql, ana)
    hidden = add_doc(sql, sam, "private")
    persona = existing_persona_of_jane(
        client, sql, jane, description="Geotech", source_ids=[first]
    ).json()["id"]

    def edit(headers=jane, **body):
        return client.patch(f"/api/personas/{persona}", headers=headers, json=body)

    def sources() -> list[int]:
        docs = client.get(f"/api/personas/{persona}/documents", headers=jane).json()
        return [d["id"] for d in docs]

    renamed = edit(name="  Ana  Lopez ", visibility="public").json()  # pasted from word
    assert (renamed["name"], renamed["visibility"], renamed["description"]) == (
        "Ana Lopez",
        "public",
        "Geotech",
    )
    assert edit(description=None).json()["description"] is None
    assert edit(source_ids=[second]).status_code == 200
    assert sources() == [second]
    assert edit(source_ids=[hidden]).status_code == 404
    assert sources() == [second]  # a refused edit changes nothing
    # kind and the contributor count have to agree
    assert edit(admin, kind="team", contributor_ids=[ana, sam]).status_code == 200
    assert edit(admin, kind="individual").status_code == 422
    assert edit(admin, contributor_ids=[ana]).status_code == 200
    assert edit(admin, kind="individual").status_code == 200


def test_an_edit_keeps_the_sources_you_cannot_see(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    admin = login(client, sql, "admin@example.com", role="admin")
    ana, sam = add_employee(sql, "Ana"), add_employee(sql, "Sam")
    mine, new, private = add_doc(sql, ana), add_doc(sql, ana), add_doc(sql, sam, "private")
    persona = existing_persona_of_jane(client, sql, jane, source_ids=[mine]).json()["id"]
    # hr adds a private file jane can't read
    client.patch(f"/api/personas/{persona}", headers=admin, json={"source_ids": [mine, private]})

    shown = [d["id"] for d in client.get(f"/api/personas/{persona}/documents", headers=jane).json()]
    assert shown == [mine]
    client.patch(f"/api/personas/{persona}", headers=jane, json={"source_ids": [*shown, new]})
    kept = sql("SELECT document_id FROM persona_sources ORDER BY 1").scalars().all()
    assert kept == sorted([mine, new, private])


def test_two_saves_at_once_both_go_through(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    ana = add_employee(sql, "Ana")
    a, b = add_doc(sql, ana), add_doc(sql, ana)
    persona = existing_persona_of_jane(client, sql, jane).json()["id"]

    # a double click on save: the persona row is locked, so the second one waits its turn
    save = ("PATCH", f"/api/personas/{persona}", jane, {"source_ids": [a, b]})
    for _ in range(3):
        assert at_once(save, save) == [200, 200]
    assert count(sql, "persona_sources") == 2


def test_an_approve_and_a_reject_at_once_cannot_both_win(client, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "v1")
    admin = login(client, sql, "admin@example.com", role="admin")

    # the draft in review is locked, so only the first decision counts. a few rounds, since a
    # race can come out right by luck
    for number in range(1, 6):
        if number > 1:
            client.put(
                f"/api/personas/{persona}/draft", headers=jane, json={"profile": f"v{number}"}
            )
        step(client, jane, persona, "draft/submit")
        version = {"number": number, "updated_at": seen_at(client, bob, persona, number)}
        approve = ("POST", f"/api/personas/{persona}/draft/approve", bob, version)
        reject_body = {**version, "note": "Not yet"}
        reject = ("POST", f"/api/personas/{persona}/draft/reject", admin, reject_body)
        approved, rejected = at_once(approve, reject)
        assert sorted([approved, rejected]) == [200, 409]
        winner = (
            ("approved", "bob@example.com")
            if approved == 200
            else ("rejected", "admin@example.com")
        )
        stored = sql(
            "SELECT status::text, reviewed_by FROM persona_revisions WHERE number = :n", n=number
        ).one()
        assert (stored[0], stored[1]) == (winner[0], user_id(sql, winner[1]))


def test_a_source_deleted_while_the_persona_is_saved_is_never_a_500(
    client,
    sql,
    storage_root,  # noqa: F811
) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    persona = existing_persona_of_jane(client, sql, jane).json()["id"]
    for _ in range(10):
        doc = upload(client, jane, PDF).json()[0]["id"]
        save = ("PATCH", f"/api/personas/{persona}", jane, {"source_ids": [doc]})
        remove = ("DELETE", f"/api/documents/{doc}", jane, None)
        saved, deleted = at_once(save, remove)
        # either the save went first (the delete then takes the source out with it), or the
        # delete did and the save finds the document gone
        assert (saved in (200, 404), deleted) == (True, 204)
    assert count(sql, "persona_sources") == 0


def test_a_persona_people_chatted_with_is_unpublished_not_deleted(client, reply, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "Ana", user_id(sql, "jane@example.com"))
    chat, asked = uuid.uuid4(), []
    record_searches(asked)
    assert ask(client, bob, "Why?", chat, persona_id=persona).status_code == 200

    # deleting would turn bob's chat into an all-documents chat
    response = client.delete(f"/api/personas/{persona}", headers=jane)
    assert (response.status_code, response.json()) == (
        409,
        {"detail": "People have chatted with this persona, unpublish it instead"},
    )
    step(client, jane, persona, "unpublish")
    # bob's next question is a 404, never a search of everything he can read
    assert ask(client, bob, "And then?", chat).status_code == 404
    assert asked == [persona]
    assert client.get(f"/api/chats/{chat}", headers=bob).status_code == 200


def test_deleting_an_unused_persona_removes_its_drafts_but_not_its_documents(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    jane_profile = linked_profile(sql, "jane@example.com", "Jane")
    doc = add_doc(sql, add_employee(sql, "Ana"))
    body = {"source_ids": [doc], "contributor_ids": [jane_profile], "profile": "v1"}
    persona = existing_persona_of_jane(client, sql, jane, **body).json()["id"]

    assert client.delete(f"/api/personas/{persona}", headers=jane).status_code == 204
    assert client.get(f"/api/personas/{persona}", headers=jane).status_code == 404
    for table in ("personas", "persona_revisions", "persona_sources", "persona_contributors"):
        assert count(sql, table) == 0
    assert count(sql, "documents") == 1  # its sources are only unlinked, not deleted


def test_unpublishing_hides_it_until_it_is_published_again(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    bob = login(client, sql, "bob@example.com")
    jane_profile = linked_profile(sql, "jane@example.com", "Jane")
    # a team persona: everyone can see one that's public, regular users included
    body = {"kind": "team", "contributor_ids": [jane_profile], "visibility": "public"}
    persona = existing_persona_of_jane(client, sql, jane, **body, profile="v1").json()["id"]
    step(client, jane, persona, "draft/submit")
    review(client, jane, persona, "approve")  # her own persona: she signs it off herself
    step(client, jane, persona, "publish")
    assert names(client, bob) == ["Ana"]

    assert step(client, jane, persona, "unpublish").json()["published"] is False
    assert names(client, bob) == []
    assert names(client, jane) == ["Ana"]  # still the owner's draft
    assert step(client, jane, persona, "unpublish").json() == {
        "detail": "This persona isn't published"
    }
    assert step(client, jane, persona, "publish").json()["published"] is True
    assert names(client, bob) == ["Ana"]


def test_an_owner_cannot_take_the_person_a_persona_is_about_off_it(client, sql) -> None:
    jane, _, persona = persona_of_bob(client, sql, "v1")
    jane_profile = linked_profile(sql, "jane@example.com", "Jane")
    admin = login(client, sql, "admin@example.com", role="admin")

    # swapping bob for herself would let jane approve her own drafts of him
    swap = {"contributor_ids": [jane_profile]}
    response = client.patch(f"/api/personas/{persona}", headers=jane, json=swap)
    assert (response.status_code, response.json()) == (
        403,
        {"detail": "Only an admin can remove a persona's other contributors"},
    )
    assert client.patch(f"/api/personas/{persona}", headers=admin, json=swap).status_code == 200


def test_an_approval_from_before_the_contributors_changed_cannot_be_published(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    bob = login(client, sql, "bob@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    jane_profile = linked_profile(sql, "jane@example.com", "Jane")
    bob_profile = linked_profile(sql, "bob@example.com", "Bob")
    persona = existing_persona_of_jane(
        client, sql, jane, contributor_ids=[jane_profile], profile="v1"
    ).json()["id"]
    step(client, jane, persona, "draft/submit")
    review(client, jane, persona, "approve")  # fine while it's only her persona

    # hr adds bob, so it's a persona of him too now: jane's sign-off isn't enough anymore
    team = {"kind": "team", "contributor_ids": [jane_profile, bob_profile]}
    client.patch(f"/api/personas/{persona}", headers=admin, json=team)
    response = step(client, jane, persona, "publish")
    assert (response.status_code, response.json()) == (
        409,
        {
            "detail": "Whoever approved it can't review it anymore, save a new draft and send it "
            "for review"
        },
    )
    # a new round that bob signs off goes through
    client.put(f"/api/personas/{persona}/draft", headers=jane, json={"profile": "v2"})
    step(client, jane, persona, "draft/submit")
    assert review(client, bob, persona, "approve", number=2).status_code == 200
    assert step(client, jane, persona, "publish").json()["profile"] == "v2"


def test_a_hidden_source_deleted_mid_save_is_not_added_back(client, sql, monkeypatch) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    admin = login(client, sql, "admin@example.com", role="admin")
    ana, sam = add_employee(sql, "Ana"), add_employee(sql, "Sam")
    mine, hidden = add_doc(sql, ana), add_doc(sql, sam, "private")
    persona = existing_persona_of_jane(client, sql, jane, source_ids=[mine]).json()["id"]
    client.patch(f"/api/personas/{persona}", headers=admin, json={"source_ids": [mine, hidden]})
    real_set_sources = routes.set_sources

    # sam deletes his private file, which jane can't see, right after her save read the
    # persona's sources, so the save still thinks it's there
    async def sam_deletes_it_mid_save(db, persona_id, ids, editor=None):
        read = db.scalars

        async def read_then_delete(*args, **kwargs):
            rows = await read(*args, **kwargs)
            db.scalars = read  # only after the first read
            sql("DELETE FROM documents WHERE id = :d", d=hidden)
            return rows

        db.scalars = read_then_delete
        return await real_set_sources(db, persona_id, ids, editor=editor)

    monkeypatch.setattr(routes, "set_sources", sam_deletes_it_mid_save)
    edit = {"source_ids": [mine]}
    assert client.patch(f"/api/personas/{persona}", headers=jane, json=edit).status_code == 200
    assert sql("SELECT document_id FROM persona_sources").scalars().all() == [mine]


def test_a_stale_approve_cannot_sign_off_a_newer_version(client, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "v1")
    admin = login(client, sql, "admin@example.com", role="admin")
    step(client, jane, persona, "draft/submit")
    # bob opens version 1, then hr rejects it and jane sends version 2
    review(client, admin, persona, "reject", note="Tweak it")
    client.put(f"/api/personas/{persona}/draft", headers=jane, json={"profile": "v2"})
    step(client, jane, persona, "draft/submit")

    # the approve click on bob's old page doesn't sign off text he never saw
    response = review(client, bob, persona, "approve", number=1)
    assert (response.status_code, response.json()) == (
        409,
        {"detail": "That version isn't the one in review, reload it"},
    )
    assert review(client, bob, persona, "approve", number=2).status_code == 200


def test_a_draft_saved_from_a_stale_page_is_a_409(client, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "v1")
    admin = login(client, sql, "admin@example.com", role="admin")
    draft = f"/api/personas/{persona}/draft"

    def loaded() -> str:  # the newest version's updated_at, what an editor's page has
        return client.get(f"/api/personas/{persona}/revisions", headers=jane).json()[0][
            "updated_at"
        ]

    # jane and hr both edit what they loaded: the second save would undo the first
    seen = loaded()
    mine = client.put(draft, headers=jane, json={"profile": "jane's rewrite", "updated_at": seen})
    assert mine.status_code == 200
    stale = client.put(draft, headers=admin, json={"profile": "typo fix", "updated_at": seen})
    assert (stale.status_code, stale.json()) == (
        409,
        {"detail": "It changed since you loaded it, reload it"},
    )
    # and she can't send text for review that someone saved over since she read it
    client.put(draft, headers=admin, json={"profile": "hr's version"})  # no check sent
    assert step(
        client, jane, persona, "draft/submit", updated_at=mine.json()["updated_at"]
    ).json() == {"detail": "It changed since you loaded it, reload it"}
    assert step(client, jane, persona, "draft/submit", updated_at=loaded()).status_code == 200

    # a page loaded before the approval is stale after it, and two editors starting the next
    # version can't both win either
    before = loaded()
    review(client, bob, persona, "approve")
    old_page = {"profile": "from before the approval", "updated_at": before}
    assert client.put(draft, headers=admin, json=old_page).status_code == 409
    seen = loaded()
    assert (
        client.put(draft, headers=jane, json={"profile": "v2", "updated_at": seen}).status_code
        == 200
    )
    assert (
        client.put(draft, headers=admin, json={"profile": "v2b", "updated_at": seen}).status_code
        == 409
    )
    assert revisions(client, jane, persona)[0] == (2, "draft", "v2")
    # the check is optional: a submit with no body at all goes through
    assert client.post(f"{draft}/submit", headers=jane).status_code == 200


def test_a_reviewer_cannot_sign_off_a_draft_rewritten_after_they_read_it(client, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "what bob read")
    admin = login(client, sql, "admin@example.com", role="admin")
    # bob reads version 1 while it's still a draft, then jane rewrites it and sends it
    seen = seen_at(client, bob, persona, 1)
    client.put(f"/api/personas/{persona}/draft", headers=jane, json={"profile": "jane's rewrite"})
    step(client, jane, persona, "draft/submit")

    # the same number, but not the text he read: approving or rejecting it is refused
    stale = (409, {"detail": "It changed since you loaded it, reload it"})
    response = review(client, bob, persona, "approve", seen=seen)
    assert (response.status_code, response.json()) == stale
    response = review(client, admin, persona, "reject", seen=seen, note="No")
    assert (response.status_code, response.json()) == stale
    assert review(client, admin, persona, "reject", number=2, note="No").status_code == 409
    # once he reloads, what he signs off is what he saw
    approved = review(client, bob, persona, "approve")
    assert (approved.status_code, approved.json()["profile"]) == (200, "jane's rewrite")


def test_an_edit_from_a_stale_page_is_a_409(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    admin = login(client, sql, "admin@example.com", role="admin")
    ana = add_employee(sql, "Ana")
    a, b, c = add_doc(sql, ana), add_doc(sql, ana), add_doc(sql, ana)
    persona = existing_persona_of_jane(client, sql, jane, source_ids=[a]).json()
    url, seen = f"/api/personas/{persona['id']}", persona["updated_at"]

    # jane adds b, then hr saves the list it loaded before that, which would drop b
    added = client.patch(url, headers=jane, json={"source_ids": [a, b], "updated_at": seen})
    assert added.status_code == 200
    stale = client.patch(url, headers=admin, json={"source_ids": [a, c], "updated_at": seen})
    assert (stale.status_code, stale.json()) == (
        409,
        {"detail": "It changed since you loaded it, reload it"},
    )
    assert sql("SELECT document_id FROM persona_sources ORDER BY 1").scalars().all() == [a, b]
    # an edit without lists is checked the same way
    assert (
        client.patch(url, headers=admin, json={"name": "B", "updated_at": seen}).status_code == 409
    )
    # with what it loads now it goes through
    fresh = client.get(url, headers=admin).json()["updated_at"]
    body = {"source_ids": [a, b, c], "updated_at": fresh}
    assert client.patch(url, headers=admin, json=body).status_code == 200

    # a javascript Date keeps only milliseconds, and that's enough. no timezone is a 422
    fresh = client.get(url, headers=admin).json()["updated_at"]
    as_js = datetime.fromisoformat(fresh.replace("Z", "+00:00")).isoformat(timespec="milliseconds")
    assert (
        client.patch(url, headers=admin, json={"name": "C", "updated_at": as_js}).status_code == 200
    )
    no_zone = {"name": "D", "updated_at": "2026-11-23T10:00:00"}
    assert client.patch(url, headers=admin, json=no_zone).status_code == 422
    # an empty edit changes nothing, so it doesn't make anyone's page stale
    fresh = client.get(url, headers=admin).json()["updated_at"]
    assert client.patch(url, headers=jane, json={}).json()["updated_at"] == fresh


def test_two_edits_from_the_same_page_cannot_both_win(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    admin = login(client, sql, "admin@example.com", role="admin")
    persona = existing_persona_of_jane(client, sql, jane).json()
    url, seen = f"/api/personas/{persona['id']}", persona["updated_at"]

    # sent at the same moment from pages loaded together: the second one waits for the lock,
    # then sees the first one's change and is refused instead of undoing it
    for round_ in range(3):
        first = ("PATCH", url, jane, {"description": f"jane {round_}", "updated_at": seen})
        second = ("PATCH", url, admin, {"description": f"hr {round_}", "updated_at": seen})
        assert sorted(at_once(first, second)) == [200, 409]
        seen = client.get(url, headers=jane).json()["updated_at"]


def test_a_save_that_waited_for_the_lock_checks_the_row_as_it_is_now(
    client, sql, monkeypatch
) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    persona = existing_persona_of_jane(client, sql, jane).json()
    real_can_manage = persona_access.can_manage

    # someone else saves right after this request looked the persona up, before it locks it.
    # the race above rarely lands in that order, this makes it happen every time
    def someone_saves_meanwhile(user, found):
        sql(
            "UPDATE personas SET updated_at = now() + interval '1 second' WHERE id = :p", p=found.id
        )
        return real_can_manage(user, found)

    monkeypatch.setattr(persona_access, "can_manage", someone_saves_meanwhile)
    stale = {"description": "from the page jane loaded", "updated_at": persona["updated_at"]}
    response = client.patch(f"/api/personas/{persona['id']}", headers=jane, json=stale)
    assert (response.status_code, response.json()) == (
        409,
        {"detail": "It changed since you loaded it, reload it"},
    )


@pytest.mark.parametrize("published", [False, True])
def test_a_reviewer_removed_while_they_reject_cannot_reject(
    client, sql, monkeypatch, published
) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    bob = login(client, sql, "bob@example.com")
    bob_profile = linked_profile(sql, "bob@example.com", "Bob")
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(sql, "Ana", owner, published=published, contributors=[bob_profile])
    number = 2 if published else 1  # a published persona already has an approved version 1
    sql(
        "INSERT INTO persona_revisions (persona_id, number, profile) VALUES (:p, :n, 'v')",
        p=persona,
        n=number,
    )
    sam = add_employee(sql, "Sam")
    step(client, jane, persona, "draft/submit")
    seen = seen_at(client, bob, persona, number)
    real_can_review = persona_access.can_review
    swapped = []

    # an admin swaps bob for sam right after bob's reject passed its check, before it saved.
    # the race rarely lands in that order, this makes it happen every time
    async def removed_meanwhile(db, user, found):
        allowed = await real_can_review(db, user, found)
        if not swapped:
            swapped.append(sam)
            sql(
                "UPDATE persona_contributors SET employee_id = :s WHERE persona_id = :p",
                s=sam,
                p=persona,
            )
        return allowed

    monkeypatch.setattr(persona_access, "can_review", removed_meanwhile)
    monkeypatch.setattr(routes, "can_review", removed_meanwhile)
    response = review(client, bob, persona, "reject", number, seen=seen, note="Too vague")
    if published:
        # he can still see it, but he's not one of its reviewers anymore
        assert response.status_code == 403
    else:
        # off the persona, he can't even see the unpublished draft anymore
        assert (response.status_code, response.json()) == (404, {"detail": "Persona not found"})
    # the draft is still waiting for a decision, so jane doesn't have to start over
    status = sql(
        "SELECT status FROM persona_revisions WHERE persona_id = :p AND number = :n",
        p=persona,
        n=number,
    ).scalar_one()
    assert status == "in_review"


# can another connection lock the persona row right now? False = someone holds the edit lock
def persona_row_is_free(database_url: str, persona: int) -> bool:
    probe = create_engine(
        database_url, poolclass=NullPool, connect_args={"options": "-c lock_timeout=300"}
    )
    try:
        with probe.begin() as conn:
            conn.execute(
                text("SELECT id FROM personas WHERE id = :p FOR NO KEY UPDATE"), {"p": persona}
            )
        return True
    except OperationalError as error:
        if not isinstance(error.orig, LockNotAvailable):
            raise  # anything else (no connection, say) must not pass as "locked"
        return False
    finally:
        probe.dispose()


def test_a_review_holds_the_persona_lock_and_a_viewer_never_takes_it(
    client, sql, monkeypatch, test_database_url
) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    bob = login(client, sql, "bob@example.com")
    carol = login(client, sql, "carol@example.com")
    bob_profile = linked_profile(sql, "bob@example.com", "Bob")
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(sql, "Ana", owner, contributors=[bob_profile])  # published, public
    sql(
        "INSERT INTO persona_revisions (persona_id, number, profile) VALUES (:p, 2, 'v2')",
        p=persona,
    )
    step(client, jane, persona, "draft/submit")
    seen = seen_at(client, bob, persona, 2)
    real_can_review = persona_access.can_review
    states = []

    # every time the reviewer is checked, looks from other connections whether the persona row
    # could be locked for an edit, and whether a chat with it could start
    async def probing(db, user, found):
        edit = persona_row_is_free(test_database_url, persona)
        states.append((edit, chat_can_start(test_database_url, owner, persona)))
        return await real_can_review(db, user, found)

    monkeypatch.setattr(persona_access, "can_review", probing)
    # carol can see it but isn't a reviewer: her 403 comes before the lock, so she can't hold
    # up the owner's edits
    assert review(client, carol, persona, "reject", 2, seen=seen, note="No").status_code == 403
    assert states == [(True, True)]
    # bob's decision holds the lock an admin's edit takes, so the two take turns, and chats
    # with the persona still start meanwhile
    states.clear()
    assert review(client, bob, persona, "reject", 2, seen=seen, note="Vague").status_code == 200
    assert states == [(True, True), (False, True)]


def test_a_reviewer_taken_off_while_waiting_for_the_lock_gets_a_404(
    client, sql, monkeypatch, test_database_url
) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "v1")
    sam = add_employee(sql, "Sam")
    step(client, jane, persona, "draft/submit")
    seen = seen_at(client, bob, persona, 1)
    real_can_review = persona_access.can_review
    holding, admin = threading.Event(), []

    # an admin's save: it holds the persona lock, swaps bob for sam, and commits only once
    # bob's reject is waiting for that lock
    def admin_saves() -> None:
        engine = create_engine(test_database_url, poolclass=NullPool)
        with engine.begin() as conn:
            conn.execute(
                text("SELECT id FROM personas WHERE id = :p FOR NO KEY UPDATE"), {"p": persona}
            )
            conn.execute(
                text("UPDATE persona_contributors SET employee_id = :s WHERE persona_id = :p"),
                {"s": sam, "p": persona},
            )
            conn.execute(
                text("UPDATE personas SET updated_at = now() WHERE id = :p"), {"p": persona}
            )
            holding.set()
            for _ in range(200):  # at most 10 s, so a missing lock fails instead of hanging
                waiting = sql(
                    "SELECT count(*) FROM pg_stat_activity"
                    " WHERE datname = current_database() AND wait_event_type = 'Lock'"
                ).scalar_one()
                if waiting:
                    break
                time.sleep(0.05)
        engine.dispose()

    async def admin_saves_meanwhile(db, user, found):
        if not admin:
            admin.append(threading.Thread(target=admin_saves))
            admin[0].start()
            holding.wait(10)
        return await real_can_review(db, user, found)

    monkeypatch.setattr(persona_access, "can_review", admin_saves_meanwhile)
    response = review(client, bob, persona, "reject", seen=seen, note="Too vague")
    admin[0].join(15)

    # the lock wait hands back the row but not the new contributors, so he's checked again:
    # he can't see the unpublished draft anymore, so it's the same 404 anyone else gets
    assert (response.status_code, response.json()) == (404, {"detail": "Persona not found"})
    assert revisions(client, jane, persona) == [(1, "in_review", "v1")]


def test_an_owner_can_leave_a_team_persona_but_not_drop_the_others(client, sql) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    admin = login(client, sql, "admin@example.com", role="admin")
    jane_profile = linked_profile(sql, "jane@example.com", "Jane")
    sam = add_employee(sql, "Sam")  # a retiree with no login, the usual case
    persona = existing_persona_of_jane(
        client, sql, jane, contributor_ids=[jane_profile], profile="v1"
    ).json()["id"]
    team = {"kind": "team", "contributor_ids": [jane_profile, sam]}
    assert client.patch(f"/api/personas/{persona}", headers=admin, json=team).status_code == 200

    # no login doesn't make sam less of someone else: jane can't drop him, and can't sign off
    # a persona that's partly about him
    only_jane = {"contributor_ids": [jane_profile]}
    response = client.patch(f"/api/personas/{persona}", headers=jane, json=only_jane)
    assert response.status_code == 403
    step(client, jane, persona, "draft/submit")
    assert review(client, jane, persona, "approve").status_code == 403
    # she can take herself off it though
    only_sam = {"contributor_ids": [sam]}
    assert client.patch(f"/api/personas/{persona}", headers=jane, json=only_sam).status_code == 200


# can a chat with the persona start right now? another connection tries, and gives up after
# 300ms if it has to wait for the persona's row lock
def chat_can_start(database_url: str, user, persona: int) -> bool:
    probe = create_engine(
        database_url, poolclass=NullPool, connect_args={"options": "-c lock_timeout=300"}
    )
    try:
        with probe.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO chat_conversations (id, user_id, title, persona_id)"
                    " VALUES (:i, :u, 'probe', :p)"
                ),
                {"i": uuid.uuid4(), "u": user, "p": persona},
            )
        return True
    except OperationalError as error:
        if not isinstance(error.orig, LockNotAvailable):
            raise  # anything else (no connection, say) must not pass as "blocked"
        return False
    finally:
        probe.dispose()


def test_a_delete_holds_off_new_chats_but_an_edit_does_not(
    client, sql, test_database_url, monkeypatch
) -> None:
    jane = login(client, sql, "jane@example.com", role="executive")
    persona = existing_persona_of_jane(client, sql, jane).json()["id"]
    jane_id = user_id(sql, "jane@example.com")
    real_managed_persona = routes.managed_persona
    could_start = []

    # tries to start a chat while the request holds the persona's lock
    async def lock_then_try_a_chat(db, user, persona_id, **options):
        locked = await real_managed_persona(db, user, persona_id, **options)
        could_start.append(chat_can_start(test_database_url, jane_id, persona_id))
        return locked

    monkeypatch.setattr(routes, "managed_persona", lock_then_try_a_chat)
    # people can keep starting chats while it's edited
    edit = {"name": "Ana Lopez"}
    assert client.patch(f"/api/personas/{persona}", headers=jane, json=edit).status_code == 200
    sql("DELETE FROM chat_conversations")  # the probe's chat, so the delete is allowed
    # but a delete makes them wait, so its "nobody chatted" check stays true until it's gone
    assert client.delete(f"/api/personas/{persona}", headers=jane).status_code == 204
    assert could_start == [True, False]


def test_only_published_personas_answer(client, reply, sql) -> None:
    jane, bob, persona = persona_of_bob(client, sql, "v1")
    record_searches([])
    # its owner and bob (who it's about) can see the draft, but it doesn't answer yet
    for who in (jane, bob):
        response = ask(client, who, "Why?", uuid.uuid4(), persona_id=persona)
        assert (response.status_code, response.json()) == (
            409,
            {"detail": "This persona isn't published"},
        )
    # so nobody can have chatted with a draft, and one that was never published can be deleted
    assert count(sql, "chat_conversations") == 0
    assert client.delete(f"/api/personas/{persona}", headers=jane).status_code == 204


def test_someone_who_can_only_view_it_never_locks_it(
    client, sql, test_database_url, monkeypatch
) -> None:
    login(client, sql, "jane@example.com", role="executive")
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "Public", user_id(sql, "jane@example.com"))
    bob_id = user_id(sql, "bob@example.com")
    real_can_manage = persona_access.can_manage
    could_start = []

    # while bob's request is being told no, can a chat with the persona still start?
    def probe_then_check(user, found):
        could_start.append(chat_can_start(test_database_url, bob_id, found.id))
        return real_can_manage(user, found)

    monkeypatch.setattr(persona_access, "can_manage", probe_then_check)
    # bob's delete is a 403 before anything is locked, so chats never wait on him
    assert client.delete(f"/api/personas/{persona}", headers=bob).status_code == 403
    assert could_start == [True]
