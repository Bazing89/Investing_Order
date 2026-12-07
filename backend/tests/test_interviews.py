"""Interview start/load/continue/complete/delete through /api/interviews (InterviewStorage)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.services.InterviewStorage import interviews
from app.services.InterviewStorage.topics import ROLE_TOPICS
from tests.test_documents import login

START = {
    "subject": "Stonegate go/no-go",
    "target_persona": "Bob Reynolds",
    "role": "Senior Geotechnical Engineer",
    "topics": ["Background", "Key decisions", "Lessons learned"],
}

# confirming for real needs embeddings and storage, the open-interview rule only needs this
CONFIRM_IT = "UPDATE interviews SET confirmed_at = now() WHERE interview_id = :i"


def start(client, headers, **overrides):
    return client.post("/api/interviews", headers=headers, json={**START, **overrides})


def turn(client, headers, interview_id, question, answer, **extra):
    body = {"question": question, "answer": answer, **extra}
    return client.post(f"/api/interviews/{interview_id}/turns", headers=headers, json=body)


def qa(body) -> list[tuple[str, str]]:
    return [(t["question"], t["answer"]) for t in body["turns"]]


# start


def test_start_resume_and_complete_interview(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    resp = start(client, jane)
    assert resp.status_code == 201
    body = resp.json()
    assert body["subject"] == START["subject"]
    assert body["target_persona"] == START["target_persona"]
    assert body["role"] == START["role"]
    assert body["topics"] == START["topics"]
    assert body["status"] == "in_progress"
    assert body["current_topic"] == 0
    assert body["turns"] == []
    assert body["ended_at"] is None
    uuid.UUID(body["interview_id"])

    owner = sql("SELECT u.email FROM interviews i JOIN users u USING (user_id)").scalar_one()
    assert owner == "jane@example.com"

    interview_id = body["interview_id"]
    turn(client, jane, interview_id, "Where did you start?", "Field work in 1998.")

    # a fresh request with a fresh session, like the page being reloaded
    loaded = client.get(f"/api/interviews/{interview_id}", headers=jane).json()
    assert loaded["subject"] == START["subject"]
    assert loaded["topics"] == START["topics"]
    assert qa(loaded) == [("Where did you start?", "Field work in 1998.")]
    assert loaded["status"] == "in_progress"

    resumable = client.get("/api/interviews?status=in_progress", headers=jane).json()["items"]
    assert [i["interview_id"] for i in resumable] == [interview_id]
    assert "turns" not in resumable[0]

    client.post(f"/api/interviews/{interview_id}/complete", headers=jane)
    assert client.get("/api/interviews?status=in_progress", headers=jane).json()["items"] == []
    completed = client.get("/api/interviews?status=completed", headers=jane).json()["items"]
    assert [i["interview_id"] for i in completed] == [interview_id]

    employee = sql(
        "SELECT e.id FROM employees e JOIN users u ON u.user_id = e.user_id "
        "WHERE u.email = 'jane@example.com'"
    ).scalar_one()
    assert body["employee_id"] == loaded["employee_id"] == employee


def test_start_trims_text_and_role_is_optional(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    body = start(client, jane, subject="  Piles  ", topics=[" Soil "], role=None).json()
    assert (body["subject"], body["topics"], body["role"]) == ("Piles", ["Soil"], None)


def test_start_rejects_missing_setup(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    assert start(client, jane, subject="   ").status_code == 422
    assert start(client, jane, target_persona="").status_code == 422
    assert start(client, jane, topics=[]).status_code == 422
    assert start(client, jane, topics=["ok", " "]).status_code == 422
    assert start(client, jane, topics=["Topic"] * 6).status_code == 422
    assert start(client, jane, full_name="   ").status_code == 422
    assert sql("SELECT count(*) FROM interviews").scalar_one() == 0


# the employee row and its name

EMPLOYEES = "SELECT full_name FROM employees ORDER BY id"


def test_start_adds_your_employee_with_your_signup_name(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")  # signs up as "Jane"
    assert start(client, jane).status_code == 201
    assert sql(EMPLOYEES).scalars().all() == ["Jane"]


def test_start_can_change_the_name(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    assert start(client, jane, full_name="  Jane   Q.  Doe ").status_code == 201
    assert sql(EMPLOYEES).scalars().all() == ["Jane Q. Doe"]
    # the account keeps the name it signed up with
    assert sql("SELECT name FROM users").scalar_one() == "Jane"


def test_start_refuses_a_name_another_employee_has(client, sql) -> None:
    sql("INSERT INTO employees (full_name) VALUES ('Jane Doe')")  # e.g. an uploaded persona
    jane = login(client, sql, "jane@example.com")

    taken = start(client, jane, full_name="jane  DOE")

    assert taken.status_code == 409
    assert taken.json()["detail"].startswith("An employee named jane DOE already exists")
    # nothing saved: no second jane doe, not even jane's own new row, and no interview
    assert sql(EMPLOYEES).scalars().all() == ["Jane Doe"]
    assert sql("SELECT count(*) FROM interviews").scalar_one() == 0
    # a different name goes through
    assert start(client, jane, full_name="Jane M. Doe").status_code == 201
    assert sql(EMPLOYEES).scalars().all() == ["Jane Doe", "Jane M. Doe"]


def test_keeping_your_own_name_is_not_a_duplicate(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    first = start(client, jane, full_name="Jane").json()["interview_id"]
    assert client.delete(f"/api/interviews/{first}", headers=jane).status_code == 204
    assert start(client, jane, full_name="JANE").status_code == 201
    assert sql(EMPLOYEES).scalars().all() == ["JANE"]


# load and resume


def test_history_pagination_keeps_older_interviews_and_owner_scope(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    first = start(client, jane).json()["interview_id"]
    start(client, bob)
    # Legacy accounts may already have multiple interviews. Starting another is blocked,
    # but listing older records must still work without exposing another user's records.
    older = sql(
        "INSERT INTO interviews (user_id, subject, status, ended_at, confirmed_at, updated_at) "
        "SELECT user_id, 'Older interview', 'completed', now(), now(), now() - interval '1 day' "
        "FROM interviews WHERE interview_id = :id RETURNING interview_id",
        id=first,
    ).scalar_one()
    page = client.get("/api/interviews?limit=1&offset=0", headers=jane)
    assert page.status_code == 200
    assert [item["interview_id"] for item in page.json()["items"]] == [first]
    page = client.get("/api/interviews?limit=1&offset=1", headers=jane)
    assert [item["interview_id"] for item in page.json()["items"]] == [str(older)]
    assert client.get("/api/interviews?limit=1&offset=2", headers=jane).json()["items"] == []
    assert client.get("/api/interviews?offset=-1", headers=jane).status_code == 422
    assert client.get("/api/interviews?scope=all&offset=1", headers=jane).status_code == 403


def test_one_unfinished_interview_at_a_time_then_as_many_as_you_like(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    first = start(client, jane).json()["interview_id"]

    # in progress, or completed but not confirmed: the page resumes it instead
    again = start(client, jane)
    assert again.status_code == 409
    assert again.json()["detail"]["interview_id"] == first
    client.post(f"/api/interviews/{first}/complete", headers=jane)
    assert start(client, jane).json()["detail"]["interview_id"] == first
    assert start(client, bob).status_code == 201  # other people aren't affected

    # confirmed, it's finished: jane can start a second, and a third after that
    sql(CONFIRM_IT, i=first)
    second = start(client, jane)
    assert second.status_code == 201
    sql(CONFIRM_IT, i=second.json()["interview_id"])
    assert start(client, jane).status_code == 201
    assert sql(
        "SELECT count(*) FROM interviews i JOIN users u ON u.user_id = i.user_id "
        "WHERE u.email = 'jane@example.com'"
    ).scalar_one() == 3
    # all on the same employee profile
    assert sql("SELECT count(DISTINCT employee_id) FROM interviews").scalar_one() == 2


def test_the_interview_counts_against_the_employee_not_just_the_user(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    first = start(client, jane).json()["interview_id"]
    # an interview for jane's profile run by another account (an old row, or an admin's)
    bob = login(client, sql, "bob@example.com")
    sql(
        "UPDATE interviews SET user_id = (SELECT user_id FROM users WHERE email = :e) "
        "WHERE interview_id = :i",
        e="bob@example.com",
        i=first,
    )
    conflict = start(client, jane)
    assert conflict.status_code == 409
    assert conflict.json()["detail"] == (
        "Your employee profile already has an interview under another account. "
        "Contact an administrator for help."
    )
    assert client.get(f"/api/interviews/{first}", headers=jane).status_code == 404
    conflict = start(client, bob)
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["interview_id"] == first
    assert client.get(f"/api/interviews/{first}", headers=bob).status_code == 200


def test_duplicate_start_prefers_own_open_interview_over_historical_matches(client, sql):
    jane = login(client, sql, "jane@example.com")
    login(client, sql, "bob@example.com")
    own = start(client, jane).json()["interview_id"]
    sql(
        "INSERT INTO interviews (user_id, employee_id, status, ended_at, confirmed_at) "
        "SELECT user_id, employee_id, 'completed', now(), now() "
        "FROM interviews WHERE interview_id = :i",
        i=own,
    )
    sql(
        "INSERT INTO interviews (user_id, employee_id) "
        "SELECT u.user_id, i.employee_id FROM interviews i CROSS JOIN users u "
        "WHERE i.interview_id = :i AND u.email = 'bob@example.com'",
        i=own,
    )
    conflict = start(client, jane)
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["interview_id"] == own


def test_topics_are_listed_for_each_role(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    roles = client.get("/api/interviews/topics", headers=jane).json()
    assert [r["role"] for r in roles] == list(ROLE_TOPICS)
    assert all(1 <= len(r["topics"]) <= 5 for r in roles)
    chosen = {"role": roles[0]["role"], "topics": roles[0]["topics"]}
    assert start(client, jane, **chosen).json()["topics"] == roles[0]["topics"]


# continue


def test_turns_are_appended_in_order_and_move_progress(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    created = start(client, jane).json()
    interview_id = created["interview_id"]

    first = turn(client, jane, interview_id, "Background?", "Twenty years in geotech.")
    assert first.status_code == 200
    assert first.json()["current_topic"] == 0

    second = turn(client, jane, interview_id, "Hardest call?", "Walking away.", current_topic=1)
    assert second.status_code == 200

    loaded = client.get(f"/api/interviews/{interview_id}", headers=jane).json()
    assert qa(loaded) == [
        ("Background?", "Twenty years in geotech."),
        ("Hardest call?", "Walking away."),
    ]
    # each turn records the topic it was about
    assert [t["topic"] for t in loaded["turns"]] == [0, 1]
    assert loaded["current_topic"] == 1
    assert loaded["updated_at"] > created["updated_at"]


def test_progress_must_point_at_a_configured_topic(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane).json()["interview_id"]
    assert turn(client, jane, interview_id, "Q?", "A.", current_topic=3).status_code == 422
    assert turn(client, jane, interview_id, "Q?", "A.", current_topic=-1).status_code == 422
    assert turn(client, jane, interview_id, " ", "A.").status_code == 422
    loaded = client.get(f"/api/interviews/{interview_id}", headers=jane).json()
    assert (loaded["turns"], loaded["current_topic"]) == ([], 0)


def test_an_answer_that_looks_like_a_new_question_stays_one_turn(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane).json()["interview_id"]
    answer = "It depends.\n\nQ: is a question I get asked a lot.\nA: and here's why."
    body = turn(client, jane, interview_id, "Why?", answer).json()
    assert qa(body) == [("Why?", answer)]


def test_turns_record_when_they_were_asked_and_answered(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane).json()["interview_id"]
    asked = datetime.now(UTC) - timedelta(minutes=2)

    first = turn(client, jane, interview_id, "Q1?", "A1.", asked_at=asked.isoformat())
    saved = first.json()["turns"][0]
    assert datetime.fromisoformat(saved["asked_at"]) == asked
    assert datetime.fromisoformat(saved["answered_at"]) > asked

    # leaving it out is fine, the answer time is still recorded
    second = turn(client, jane, interview_id, "Q2?", "A2.").json()["turns"][1]
    assert (second["asked_at"], second["answered_at"] is not None) == (None, True)

    # a client clock running ahead is capped at the answer time instead of failing
    future = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    third = turn(client, jane, interview_id, "Q3?", "A3.", asked_at=future)
    assert third.status_code == 200
    capped = third.json()["turns"][2]
    assert capped["asked_at"] == capped["answered_at"]

    # a time without a timezone is ambiguous
    naive = datetime.now().isoformat()
    assert turn(client, jane, interview_id, "Q4?", "A4.", asked_at=naive).status_code == 422


def test_null_characters_are_rejected_not_a_server_error(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    assert start(client, jane, subject="a\x00b").status_code == 422
    assert start(client, jane, target_persona="\x00").status_code == 422
    assert start(client, jane, role="Engineer\x00").status_code == 422
    assert start(client, jane, topics=["Soil\x00"]).status_code == 422
    assert sql("SELECT count(*) FROM interviews").scalar_one() == 0

    interview_id = start(client, jane).json()["interview_id"]
    assert turn(client, jane, interview_id, "Q\x00?", "A.").status_code == 422
    assert turn(client, jane, interview_id, "Q?", "A\x00.").status_code == 422
    assert sql("SELECT count(*) FROM interview_turns").scalar_one() == 0


# complete


def test_complete_ends_the_interview_and_stops_new_turns(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane).json()["interview_id"]
    turn(client, jane, interview_id, "Q?", "A.")

    done = client.post(f"/api/interviews/{interview_id}/complete", headers=jane)
    assert done.status_code == 200
    assert done.json()["status"] == "completed"
    assert done.json()["ended_at"] is not None

    blocked = turn(client, jane, interview_id, "One more?", "No.")
    assert blocked.status_code == 409

    loaded = client.get(f"/api/interviews/{interview_id}", headers=jane).json()
    assert loaded["status"] == "completed"
    assert qa(loaded) == [("Q?", "A.")]

    again = client.post(f"/api/interviews/{interview_id}/complete", headers=jane)
    assert again.status_code == 200
    assert again.json()["ended_at"] == done.json()["ended_at"]


# another request changing the interview between our read and our write


@pytest.fixture
def after_read(monkeypatch, sql):
    """Commit a competing request before the service locks and reads the interview.

    Once the lock is held, a second session cannot change the row until commit.
    """
    statements: list[str] = []
    original = interviews.get

    async def change_then_read(db, user, interview_id, *, lock=False):
        if lock:
            for statement in statements:
                sql(statement, i=interview_id)
            statements.clear()
        return await original(db, user, interview_id, lock=lock)

    monkeypatch.setattr(interviews, "get", change_then_read)
    return statements


DELETE_IT = "DELETE FROM interviews WHERE interview_id = :i"
COMPLETE_IT = "UPDATE interviews SET status = 'completed', ended_at = now() WHERE interview_id = :i"


def test_a_turn_for_an_interview_deleted_meanwhile_is_not_found(client, sql, after_read) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane).json()["interview_id"]
    after_read.append(DELETE_IT)
    assert turn(client, jane, interview_id, "Q?", "A.").status_code == 404
    assert sql("SELECT count(*) FROM interview_turns").scalar_one() == 0


def test_a_turn_for_an_interview_completed_meanwhile_conflicts(client, sql, after_read) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane).json()["interview_id"]
    after_read.append(COMPLETE_IT)
    assert turn(client, jane, interview_id, "Q?", "A.").status_code == 409
    assert sql("SELECT count(*) FROM interview_turns").scalar_one() == 0


def test_a_turn_for_an_interview_the_agent_answered_meanwhile_conflicts(
    client, sql, after_read
) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane).json()["interview_id"]
    # the agent's saved state, as an /answer finishing in between would leave it
    after_read.append(
        "INSERT INTO checkpoints (thread_id, checkpoint_id, checkpoint) VALUES (:i, '1', '{}')"
    )
    assert turn(client, jane, interview_id, "Q?", "A.").status_code == 409
    assert sql("SELECT count(*) FROM interview_turns").scalar_one() == 0


def test_completing_an_interview_deleted_meanwhile_is_not_found(client, sql, after_read) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane).json()["interview_id"]
    after_read.append(DELETE_IT)
    assert client.post(f"/api/interviews/{interview_id}/complete", headers=jane).status_code == 404


def test_completing_an_interview_completed_meanwhile_returns_it(client, sql, after_read) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane).json()["interview_id"]
    after_read.append(COMPLETE_IT)
    done = client.post(f"/api/interviews/{interview_id}/complete", headers=jane)
    assert done.status_code == 200
    saved = sql("SELECT ended_at FROM interviews WHERE interview_id = :i", i=interview_id)
    # the other request's end time is kept
    assert datetime.fromisoformat(done.json()["ended_at"]) == saved.scalar_one()


# delete


def test_delete_removes_the_interview(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    done = start(client, jane).json()["interview_id"]
    turn(client, jane, done, "Q?", "A.")
    client.post(f"/api/interviews/{done}/complete", headers=jane)
    sql(CONFIRM_IT, i=done)
    kept = start(client, bob).json()["interview_id"]

    assert client.delete(f"/api/interviews/{done}", headers=jane).status_code == 204

    assert client.get(f"/api/interviews/{done}", headers=jane).status_code == 404
    assert turn(client, jane, done, "Q?", "A.").status_code == 404
    assert client.get("/api/interviews", headers=jane).json()["items"] == []
    items = client.get("/api/interviews", headers=bob).json()["items"]
    assert [i["interview_id"] for i in items] == [kept]
    assert sql("SELECT count(*) FROM interviews").scalar_one() == 1
    # the deleted interview's turns went with it
    assert sql("SELECT count(*) FROM interview_turns").scalar_one() == 0

    # deleting again is a 404, not a silent success
    assert client.delete(f"/api/interviews/{done}", headers=jane).status_code == 404


# ownership


def test_other_users_interviews_are_not_found(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    interview_id = start(client, jane).json()["interview_id"]

    assert client.get(f"/api/interviews/{interview_id}", headers=bob).status_code == 404
    assert turn(client, bob, interview_id, "Q?", "A.").status_code == 404
    assert client.post(f"/api/interviews/{interview_id}/complete", headers=bob).status_code == 404
    assert client.delete(f"/api/interviews/{interview_id}", headers=bob).status_code == 404
    assert client.get("/api/interviews", headers=bob).json()["items"] == []

    # nothing changed for jane
    loaded = client.get(f"/api/interviews/{interview_id}", headers=jane).json()
    assert (loaded["status"], loaded["turns"]) == ("in_progress", [])


def test_admins_can_review_everyones_interviews_but_not_change_them(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    janes = start(client, jane).json()["interview_id"]
    turn(client, jane, janes, "Q?", "A.")
    client.post(f"/api/interviews/{janes}/complete", headers=jane)
    bobs = start(client, bob).json()["interview_id"]

    # by default an admin's list is still just their own, so resuming isn't affected
    assert client.get("/api/interviews", headers=boss).json()["items"] == []

    everyone = client.get("/api/interviews?scope=all", headers=boss).json()["items"]
    assert {i["interview_id"] for i in everyone} == {janes, bobs}
    done = client.get("/api/interviews?scope=all&status=completed", headers=boss).json()["items"]
    assert [(i["interview_id"], i["user_id"]) for i in done] == [
        (janes, str(sql("SELECT user_id FROM users WHERE email = 'jane@example.com'").scalar_one()))
    ]

    loaded = client.get(f"/api/interviews/{janes}", headers=boss).json()
    assert (loaded["status"], qa(loaded)) == ("completed", [("Q?", "A.")])

    # read only: writes still 404 for anyone but the owner
    assert turn(client, boss, bobs, "Q?", "A.").status_code == 404
    assert client.post(f"/api/interviews/{bobs}/complete", headers=boss).status_code == 404
    assert client.delete(f"/api/interviews/{bobs}", headers=boss).status_code == 404
    assert client.get(f"/api/interviews/{bobs}", headers=bob).json()["status"] == "in_progress"


def test_only_admins_can_list_everyones_interviews(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    assert client.get("/api/interviews?scope=all", headers=jane).status_code == 403
    assert client.get("/api/interviews?scope=bogus", headers=jane).status_code == 422


def test_unknown_interview_is_not_found(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    assert client.get(f"/api/interviews/{uuid.uuid4()}", headers=jane).status_code == 404


def test_interviews_need_a_login(client) -> None:
    some_id = uuid.uuid4()
    assert client.post("/api/interviews", json=START).status_code == 401
    assert client.get("/api/interviews").status_code == 401
    assert client.get("/api/interviews/topics").status_code == 401
    assert client.get(f"/api/interviews/{some_id}").status_code == 401
    turn_body = {"question": "Q?", "answer": "A."}
    assert client.post(f"/api/interviews/{some_id}/turns", json=turn_body).status_code == 401
    assert client.post(f"/api/interviews/{some_id}/complete").status_code == 401
    assert client.delete(f"/api/interviews/{some_id}").status_code == 401


def test_manual_turn_time_caps_long_gaps(client, sql, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "chat_idle_minutes", 2)
    headers = login(client, sql, "clock@example.com")
    interview_id = start(client, headers).json()["interview_id"]
    sql(
        "UPDATE interviews SET updated_at = now() - interval '1 day' WHERE interview_id = :i",
        i=interview_id,
    )
    loaded = client.get(f"/api/interviews/{interview_id}", headers=headers).json()
    assert loaded["answer_interval_limit_ms"] == 120000
    gap_ms = (
        datetime.fromisoformat(loaded["server_time"]) - datetime.fromisoformat(loaded["updated_at"])
    ).total_seconds() * 1000
    displayed_ms = loaded["clock_ms"] + min(gap_ms, loaded["answer_interval_limit_ms"])
    saved = turn(client, headers, interview_id, "Q?", "A.")
    assert saved.status_code == 200
    assert saved.json()["clock_ms"] == get_settings().chat_idle_minutes * 60000
    assert saved.json()["clock_ms"] == displayed_ms
    path = f"/api/interviews/{interview_id}"
    done = client.post(path + "/complete", headers=headers).json()
    assert done["clock_ms"] == saved.json()["clock_ms"]
    assert client.get(path, headers=headers).json()["clock_ms"] == done["clock_ms"]


# the name and job title on the setup form


def test_profile_starts_from_the_signup_name_with_no_title(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    assert client.get("/api/interviews/profile", headers=jane).json() == {
        "full_name": "Jane",
        "title": None,
        "discipline": None,
        "office": None,
    }
    # just looking doesn't make an employee
    assert sql(EMPLOYEES).scalars().all() == []


def test_profile_remembers_the_name_and_title(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    body = {
        "full_name": " Jane  Doe ",
        "title": "  Senior   Principal ",
        "discipline": " Civil ",
        "office": "New Haven,  CT",
    }

    saved = client.put("/api/interviews/profile", headers=jane, json=body)

    assert saved.status_code == 200
    expected = {
        "full_name": "Jane Doe",
        "title": "Senior Principal",
        "discipline": "Civil",
        "office": "New Haven, CT",
    }
    assert saved.json() == expected
    assert client.get("/api/interviews/profile", headers=jane).json() == expected
    # changing only the title keeps the rest, and it's still one row
    changed = client.put("/api/interviews/profile", headers=jane, json={"title": "Principal"})
    assert changed.json() == {**expected, "title": "Principal"}
    assert sql(
        "SELECT full_name, title, discipline, discipline_status, discipline_model, office "
        "FROM employees"
    ).all() == [("Jane Doe", "Principal", "Civil", "complete", "user", "New Haven, CT")]
    # the interview uses the same row
    assert start(client, jane).status_code == 201
    assert sql("SELECT count(*) FROM employees").scalar_one() == 1


def test_profile_refuses_a_name_another_employee_has(client, sql) -> None:
    sql("INSERT INTO employees (full_name) VALUES ('Jane Doe')")
    jane = login(client, sql, "jane@example.com")

    taken = client.put(
        "/api/interviews/profile", headers=jane, json={"full_name": "JANE DOE", "title": "PM"}
    )

    assert taken.status_code == 409
    assert sql("SELECT full_name, title FROM employees").all() == [("Jane Doe", None)]


def test_profile_rejects_blank_fields(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    for body in ({"full_name": "  "}, {"title": ""}, {"office": " "}, {"discipline": "x" * 201}):
        assert client.put("/api/interviews/profile", headers=jane, json=body).status_code == 422
