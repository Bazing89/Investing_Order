import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import quote

import pytest

from tests.test_chats import add_document, add_employee, user_id
from tests.test_documents import login


def report(client, headers, query=""):
    response = client.get(f"/api/analytics/captures?{query}", headers=headers)
    assert response.status_code == 200
    return response.json()


def test_capture_scope_subject_and_linked_transcript_deduplication(client, sql):
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    jane_id = user_id(sql, "jane@example.com")
    boss_id = user_id(sql, "boss@example.com")
    employee = add_employee(sql, "Knowledge subject")
    attached = add_document(sql, employee, jane_id)
    detached = add_document(sql, employee, jane_id)
    admin_upload = add_document(sql, employee, boss_id)
    sql("UPDATE documents SET doc_type = 'interview' WHERE id IN (:a, :d)", a=attached, d=detached)
    interview = uuid.uuid4()
    sql(
        "INSERT INTO interviews (interview_id, user_id, employee_id, subject, status, "
        "document_id, ended_at, confirmed_at) "
        "VALUES (:i, :u, :e, 'Lessons', 'completed', :d, now(), now())",
        i=interview,
        u=jane_id,
        e=employee,
        d=attached,
    )
    sql(
        "INSERT INTO interview_turns (interview_id, question, answer) VALUES (:i, 'Q', 'A')",
        i=interview,
    )
    own = report(client, jane)["items"]
    assert {(r["kind"], r["id"]) for r in own} == {
        ("interview", str(interview)),
        ("document", str(detached)),
    }
    captured = next(r for r in own if r["kind"] == "interview")
    assert captured["turns"] == 1 and captured["confirmed_at"] is not None
    assert captured["status"] == "completed"
    assert captured["employee"] == "Knowledge subject"
    all_items = report(client, boss)["items"]
    uploaded = next(r for r in all_items if r["id"] == str(admin_upload))
    assert uploaded["user_id"] == str(boss_id)
    assert uploaded["employee_id"] == employee
    assert len(all_items) == 3


def test_capture_pages_and_date_window(client, sql):
    jane = login(client, sql, "jane@example.com")
    owner = user_id(sql, "jane@example.com")
    employee = add_employee(sql, "Subject")
    ids = [add_document(sql, employee, owner) for _ in range(3)]
    # Equal timestamps exercise deterministic page tie-breaking.
    sql("UPDATE documents SET uploaded_at = date_trunc('day', now())")
    old = add_document(sql, employee, owner)
    sql("UPDATE documents SET uploaded_at = now() - interval '40 days' WHERE id = :d", d=old)
    first = report(client, jane, "limit=2&days=30")
    second = report(client, jane, f"limit=2&days=30&cursor={quote(first['next_cursor'])}")
    assert first["next_cursor"] is not None and second["next_cursor"] is None
    assert {r["id"] for r in first["items"] + second["items"]} == set(map(str, ids))
    assert len(report(client, jane, "days=90")["items"]) == 4
    # picked dates: only the old upload falls between 45 and 35 days ago
    today = datetime.now(UTC).date()
    picked = report(client, jane, f"start={today - timedelta(45)}&end={today - timedelta(35)}")
    assert [r["id"] for r in picked["items"]] == [str(old)]


def test_capture_requires_authentication(client):
    assert client.get("/api/analytics/captures").status_code == 401


@pytest.mark.parametrize(
    "query",
    [
        "days=0",
        "days=366",
        "cursor=invalid",
        "limit=0",
        "limit=101",
        "start=2026-11-01",
        "start=2026-11-02&end=2026-11-01",
        "start=0001-01-05&end=0001-01-10",
        # a NUL in the cursor used to reach postgres and come back as a 500
        "cursor=2026-11-01T00:00:00%2B00:00|document|%00",
    ],
)
def test_capture_bounds(client, sql, query):
    jane = login(client, sql, "jane@example.com")
    assert client.get(f"/api/analytics/captures?{query}", headers=jane).status_code == 422
