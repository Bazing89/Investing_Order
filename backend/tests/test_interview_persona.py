"""Confirming an interview builds it into a persona, and the Sharing step makes that persona
available (LAN-89)."""

import pytest

from app.core.config import get_settings
from app.main import app
from app.services import llm
from app.services.InterviewStorage.topics import ROLE_TOPICS
from tests.test_documents import login, upload
from tests.test_interviews import start, turn

ROLE = next(iter(ROLE_TOPICS))


class Model:
    """Stands in for the chat model: replies with `profile`, or raises when it's None."""

    def __init__(self) -> None:
        self.profile: str | None = "## Who this is\nA geotechnical engineer."
        self.calls: list[list] = []

    async def ainvoke(self, messages):
        self.calls.append(messages)
        if self.profile is None:
            raise RuntimeError("model down")
        return type("Reply", (), {"content": self.profile})()


@pytest.fixture
def model(client, monkeypatch, tmp_path) -> Model:
    settings = get_settings().model_copy(update={"storage_root": str(tmp_path)})
    app.dependency_overrides[get_settings] = lambda: settings
    fake = Model()
    monkeypatch.setattr(llm, "chat_model", lambda settings: fake)
    return fake


def interview(client, headers, answer="Forty feet.", **setup) -> str:
    """Runs an interview to a confirmed transcript, returns its path."""
    interview_id = start(client, headers, **setup).json()["interview_id"]
    turns = turn(client, headers, interview_id, "What depth?", answer).json()["turns"]
    path = f"/api/interviews/{interview_id}"
    client.post(path + "/complete", headers=headers).raise_for_status()
    body = {"answers": [{"id": turns[0]["id"], "answer": answer}]}
    client.post(path + "/confirm", headers=headers, json=body).raise_for_status()
    return path


def revisions(client, headers, persona_id):
    return client.get(f"/api/personas/{persona_id}/revisions", headers=headers).json()


def names(client, headers) -> list[str]:
    return [p["name"] for p in client.get("/api/personas", headers=headers).json()]


def test_confirming_builds_your_own_persona_as_a_private_draft(client, sql, model):
    jane = login(client, sql, "jane@example.com")
    other = login(client, sql, "other@example.com")
    record = client.get(interview(client, jane), headers=jane).json()
    assert record["persona_target"] == "individual"
    assert record["persona_status"] == "drafted"
    persona_id = record["persona_id"]

    persona = client.get(f"/api/personas/{persona_id}", headers=jane).json()
    assert (persona["name"], persona["kind"], persona["published"]) == ("Jane", "individual", False)
    assert persona["can_manage"] and persona["can_share"]
    assert [c["full_name"] for c in persona["contributors"]] == ["Jane"]
    assert persona["source_count"] == 1
    [draft] = revisions(client, jane, persona_id)
    assert (draft["status"], draft["profile"]) == ("draft", model.profile)
    # the model saw the answer, not just the question
    assert "Forty feet." in model.calls[0][1][1]
    # nobody else sees a draft
    assert names(client, other) == []


def test_without_the_model_the_interview_is_appended(client, sql, model):
    model.profile = None
    jane = login(client, sql, "jane@example.com")
    persona_id = client.get(interview(client, jane), headers=jane).json()["persona_id"]
    [draft] = revisions(client, jane, persona_id)
    assert draft["profile"].startswith("# Jane\n\n## Interview with Jane")
    assert "### What depth?\n\nForty feet." in draft["profile"]


def test_making_it_available_publishes_and_shares_it(client, sql, model):
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    # an executive: a regular user only sees team personas shared with everyone (roles.py)
    eve = login(client, sql, "eve@example.com", role="executive")
    persona_id = client.get(interview(client, jane), headers=jane).json()["persona_id"]
    bob_id = client.get("/api/users/me", headers=bob).json()["user_id"]
    path = f"/api/personas/{persona_id}"

    # bob can't share jane's persona, even once he can see it
    everyone = {"availability": "everyone"}
    assert client.post(path + "/make-available", headers=bob, json=everyone).status_code == 404
    body = {"availability": "named", "user_ids": [bob_id]}
    blocked = client.post(path + "/make-available", headers=jane, json=body)
    assert blocked.status_code == 409
    assert not client.get(path, headers=jane).json()["published"]
    assert revisions(client, jane, persona_id)[0]["status"] == "draft"
    sql(
        "INSERT INTO document_access (document_id, user_id) "
        "SELECT document_id, :u FROM interviews WHERE persona_id = :p",
        u=bob_id,
        p=persona_id,
    )
    response = client.post(path + "/make-available", headers=jane, json=body)
    assert response.status_code == 200, response.text
    assert response.json()["published"] and response.json()["profile"] == model.profile
    assert [r["status"] for r in revisions(client, jane, persona_id)] == ["approved"]
    assert names(client, bob) == ["Jane"] and names(client, eve) == []
    sharing = client.get(path + "/sharing", headers=jane).json()
    assert sharing["availability"] == "named"
    assert [u["email"] for u in sharing["users"]] == ["bob@example.com"]
    assert client.get(path + "/sharing", headers=bob).status_code == 403

    # changing it later only changes who can see it
    blocked = client.put(path + "/sharing", headers=jane, json={"availability": "everyone"})
    assert blocked.status_code == 409
    assert client.get(path + "/sharing", headers=jane).json()["availability"] == "named"
    sql(
        "UPDATE documents SET confidentiality = 'public' WHERE id IN "
        "(SELECT document_id FROM interviews WHERE persona_id = :p)",
        p=persona_id,
    )
    everyone = client.put(path + "/sharing", headers=jane, json={"availability": "everyone"})
    assert everyone.json() == {"availability": "everyone", "published": True, "users": []}
    assert names(client, eve) == ["Jane"]
    client.put(path + "/sharing", headers=jane, json={"availability": "private"}).raise_for_status()
    assert names(client, bob) == [] and names(client, eve) == []
    # pressing it again with nothing new keeps the same version live
    again = client.post(path + "/make-available", headers=jane, json={"availability": "everyone"})
    assert again.status_code == 200 and names(client, eve) == ["Jane"]


def test_sharing_bodies_are_checked(client, sql, model):
    jane = login(client, sql, "jane@example.com")
    persona_id = client.get(interview(client, jane), headers=jane).json()["persona_id"]
    path = f"/api/personas/{persona_id}/make-available"
    assert client.post(path, headers=jane, json={"availability": "named"}).status_code == 422
    stranger = {"availability": "named", "user_ids": ["00000000-0000-0000-0000-000000000001"]}
    assert client.post(path, headers=jane, json=stranger).status_code == 404
    assert not client.get(f"/api/personas/{persona_id}", headers=jane).json()["published"]


def test_role_interviews_share_one_team_persona(client, sql, model):
    ann = login(client, sql, "ann@example.com", role="admin")
    ben = login(client, sql, "ben@example.com", role="admin")
    cat = login(client, sql, "cat@example.com")
    setup = {"persona_target": "role", "role": ROLE}
    first = client.get(interview(client, ann, **setup), headers=ann).json()
    model.profile = "## Who this is\nCivil engineers, merged."
    second = client.get(interview(client, ben, answer="Thirty feet.", **setup), headers=ben).json()
    # Existing contributors keep their access when their admin role is removed.
    sql("UPDATE users SET role = 'user' WHERE email IN ('ann@example.com', 'ben@example.com')")
    assert first["persona_id"] == second["persona_id"]
    persona_id = first["persona_id"]

    persona = client.get(f"/api/personas/{persona_id}", headers=ben).json()
    assert (persona["name"], persona["kind"]) == (ROLE, "team")
    assert {c["full_name"] for c in persona["contributors"]} == {"Ann", "Ben"}
    # nobody owns it, its contributors can share it
    assert not persona["can_manage"] and persona["can_share"]
    # the second interview went into the same open draft, merged with the first
    assert revisions(client, ben, persona_id) == []  # Ann's transcript is still private.
    sql(
        "UPDATE documents SET confidentiality = 'public' WHERE id IN "
        "(SELECT document_id FROM interviews WHERE persona_id = :p)",
        p=persona_id,
    )
    [draft] = revisions(client, ben, persona_id)
    assert draft["profile"] == model.profile
    assert "A geotechnical engineer." in model.calls[1][1][1]
    assert set(
        sql(
            "SELECT unnest(source_document_ids) FROM persona_revisions WHERE persona_id = :p",
            p=persona_id,
        ).scalars()
    ) == {
        first["document_id"],
        second["document_id"],
    }

    response = client.post(
        f"/api/personas/{persona_id}/make-available", headers=ben, json={"availability": "everyone"}
    )
    assert response.status_code == 200, response.text
    assert names(client, cat) == [ROLE]


def test_a_role_interview_needs_a_listed_role(client, sql):
    jane = login(client, sql, "jane@example.com")
    assert start(client, jane, persona_target="role", role=None).status_code == 422
    assert start(client, jane, persona_target="role", role="Made Up").status_code == 422


def test_a_role_interview_never_joins_a_team_persona_by_its_name(client, sql, model):
    # a team persona someone else made, named like the role: the interview mustn't make
    # its interviewee a contributor (who could then share it)
    admin = login(client, sql, "admin@example.com", role="admin")
    made = client.post("/api/personas", headers=admin, json={"name": ROLE, "kind": "team"}).json()
    ann = login(client, sql, "ann@example.com", role="admin")
    path = interview(client, ann, persona_target="role", role=ROLE)
    sql("UPDATE users SET role = 'user' WHERE email = 'ann@example.com'")
    record = client.get(path, headers=ann).json()
    assert record["persona_id"] != made["id"]
    assert client.get(f"/api/personas/{made['id']}", headers=admin).json()["contributors"] == []
    assert client.get(f"/api/personas/{made['id']}", headers=ann).status_code == 404


def test_a_build_waits_while_a_version_is_in_review(client, sql, model):
    admin = login(client, sql, "admin@example.com", role="admin")
    ann = login(client, sql, "ann@example.com", role="admin")
    ben = login(client, sql, "ben@example.com", role="admin")
    setup = {"persona_target": "role", "role": ROLE}
    persona_id = client.get(interview(client, ann, **setup), headers=ann).json()["persona_id"]
    path = f"/api/personas/{persona_id}"
    client.post(path + "/draft/submit", headers=admin).raise_for_status()

    waiting = interview(client, ben, **setup)
    assert client.get(waiting, headers=ben).json()["persona_status"] == "deferred"
    # the sharing step can't skip the review that's going on
    blocked = client.post(path + "/make-available", headers=ben, json={"availability": "everyone"})
    assert blocked.status_code == 409

    [in_review] = revisions(client, admin, persona_id)
    seen = {"number": in_review["number"], "updated_at": in_review["updated_at"]}
    client.post(path + "/draft/approve", headers=admin, json=seen).raise_for_status()
    # the decision ran ben's build: a new draft on top of the approved version
    assert client.get(waiting, headers=ben).json()["persona_status"] == "drafted"
    assert [r["status"] for r in revisions(client, admin, persona_id)] == ["draft", "approved"]


def test_a_failed_build_can_be_retried(client, sql, model):
    jane = login(client, sql, "jane@example.com")
    path = interview(client, jane)
    assert client.post(path + "/persona/retry", headers=jane).status_code == 409  # it's drafted
    sql("UPDATE interviews SET persona_status = 'failed', persona_error = 'x', persona_id = NULL")
    sql("DELETE FROM personas")
    response = client.post(path + "/persona/retry", headers=jane)
    assert response.status_code == 202
    record = client.get(path, headers=jane).json()
    assert (record["persona_status"], record["persona_error"]) == ("drafted", None)
    assert names(client, jane) == ["Jane"]


def test_confirming_twice_builds_once(client, sql, model):
    jane = login(client, sql, "jane@example.com")
    path = interview(client, jane)
    record = client.get(path, headers=jane).json()
    body = {"answers": [{"id": record["turns"][0]["id"], "answer": "Forty feet."}]}
    client.post(path + "/confirm", headers=jane, json=body).raise_for_status()
    assert len(model.calls) == 1
    assert len(revisions(client, jane, record["persona_id"])) == 1


@pytest.mark.parametrize("role", ["user", "executive"])
def test_normal_accounts_update_one_persona_with_interviews_and_documents(
    client,
    sql,
    model,
    role,
):
    jane = login(client, sql, "jane@example.com", role=role)
    first_doc = upload(
        client, jane, ("notes.md", b"# Site knowledge\nCheck the clay.", "text/markdown")
    ).json()[0]
    first = client.get(interview(client, jane), headers=jane).json()
    second = client.get(interview(client, jane, answer="Thirty feet."), headers=jane).json()
    assert first["persona_id"] == second["persona_id"]
    assert sql("SELECT count(*) FROM personas").scalar_one() == 1
    later = upload(
        client, jane, ("later.md", b"# Lessons\nReview the boring logs.", "text/markdown")
    ).json()[0]
    sources = client.get(f"/api/personas/{first['persona_id']}/documents", headers=jane).json()
    assert {d["id"] for d in sources} == {
        first_doc["id"],
        later["id"],
        first["document_id"],
        second["document_id"],
    }
    assert start(client, jane, persona_target="role", role=ROLE).status_code == 403
    assert client.post("/api/personas", headers=jane, json={"name": "Another"}).status_code == 403
    assert sql("SELECT count(*) FROM personas").scalar_one() == 1


def test_removing_your_contributor_link_does_not_allow_a_second_persona(client, sql, model):
    jane = login(client, sql, "jane@example.com")
    first = client.get(interview(client, jane), headers=jane).json()
    sql("DELETE FROM persona_contributors WHERE persona_id = :p", p=first["persona_id"])
    second = client.get(interview(client, jane), headers=jane).json()
    assert first["persona_id"] == second["persona_id"]
    assert sql("SELECT count(*) FROM personas").scalar_one() == 1


def test_an_admins_own_interview_never_updates_an_imported_persona(client, sql, model):
    admin = login(client, sql, "admin@example.com", role="admin")
    upload(
        client,
        admin,
        ("Bob_Persona_Profile.md", b"**Name:** Bob Reynolds\nAirport strategy.", "text/markdown"),
    )
    [bob] = client.get("/api/personas", headers=admin).json()
    own = client.get(interview(client, admin), headers=admin).json()
    assert own["persona_id"] != bob["id"]
    assert sql("SELECT count(*) FROM personas").scalar_one() == 2
    bob_sources = client.get(f"/api/personas/{bob['id']}/documents", headers=admin).json()
    assert len(bob_sources) == 1
    assert bob_sources[0]["filename"] == "Bob_Persona_Profile.md"


def test_searching_colleagues(client, sql):
    jane = login(client, sql, "jane@example.com")
    login(client, sql, "janet@example.com")
    login(client, sql, "bob@example.com")
    found = client.get("/api/users/search", headers=jane, params={"q": "jan"}).json()
    assert [u["email"] for u in found] == ["janet@example.com"]  # never yourself
    assert set(found[0]) == {"user_id", "name", "email"}
    assert client.get("/api/users/search", headers=jane, params={"q": "j"}).status_code == 422
    # % is a character to find, not a wildcard
    assert client.get("/api/users/search", headers=jane, params={"q": "%%"}).json() == []
