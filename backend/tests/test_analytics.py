"""Analytics is read from the stored chats, so these tests chat through /api/chat (with the
fake model from the `reply` fixture) and then read the summary."""

import uuid
from datetime import UTC, datetime, timedelta

from tests.test_chats import add_document, add_employee, ask, user_id
from tests.test_documents import login
from tests.test_personas import add_persona


def summary(client, headers, days=30):
    return client.get(f"/api/analytics/chat/summary?days={days}", headers=headers)


def test_summary_needs_login(client) -> None:
    assert client.get("/api/analytics/chat/summary").status_code == 401


def test_summary_rejects_bad_ranges(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    assert summary(client, jane, days=0).status_code == 422
    assert summary(client, jane, days=366).status_code == 422


def between(client, headers, start, end):
    return client.get(f"/api/analytics/chat/summary?start={start}&end={end}", headers=headers)


def test_summary_picked_dates(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    today = datetime.now(UTC).date()
    old, recent = uuid.uuid4(), uuid.uuid4()
    ask(client, jane, "Why did we pick piles?", old)
    ask(client, jane, "What about the footings?", recent)
    sql(
        "UPDATE chat_messages SET created_at = now() - interval '40 days' "
        "WHERE conversation_id = :c",
        c=old,
    )

    first, last = today - timedelta(days=45), today - timedelta(days=35)
    data = between(client, jane, first, last).json()
    assert data["from"] == str(first) and data["to"] == str(last)
    assert data["conversations"] == 1 and len(data["daily"]) == 11
    # the panels follow the picked dates too, not only the totals
    assert [q["question"] for q in data["questions"]] == ["Why did we pick piles?"]
    assert data["depth"]["conversations"] == 1 and data["outcomes"]["answered"] == 1
    # the period before is just as long and ends the day before start
    assert data["previous"]["from"] == str(first - timedelta(days=11))
    assert data["previous"]["to"] == str(first - timedelta(days=1))
    # start and end win over days, and a future end just means today
    url = f"/api/analytics/chat/summary?days=7&start={first}&end={today + timedelta(days=3)}"
    data = client.get(url, headers=jane).json()
    assert data["from"] == str(first) and data["to"] == str(today)
    assert data["conversations"] == 2
    assert len(data["questions"]) == 2


def test_summary_rejects_bad_picked_dates(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    today = datetime.now(UTC).date()
    url = "/api/analytics/chat/summary"
    assert client.get(f"{url}?start={today}", headers=jane).status_code == 422
    assert client.get(f"{url}?end={today}", headers=jane).status_code == 422
    assert client.get(f"{url}?start=2026-13-01&end={today}", headers=jane).status_code == 422
    assert between(client, jane, today, today - timedelta(days=1)).status_code == 422
    # 366 days is one too many, 365 is fine
    assert between(client, jane, today - timedelta(days=365), today).status_code == 422
    assert between(client, jane, today - timedelta(days=364), today).status_code == 200
    # nothing before 2000. a start near year 1 used to crash working out the period before it
    assert between(client, jane, "1999-12-25", "2000-01-05").status_code == 422
    assert between(client, jane, "0001-01-05", "0001-01-10").status_code == 422


def test_summary_counts_stored_chats(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    data = summary(client, jane, days=7).json()
    today = datetime.now(UTC).date()
    assert data["from"] == str(today - timedelta(days=6))
    assert data["to"] == str(today)
    assert data["scope"] == "own"
    assert data["conversations"] == 0 and data["usage_ms"] == 0
    assert data["answered_rate"] is None
    assert data["used_personas"] == 0 and data["persona_users"] == []

    jane_id = user_id(sql, "jane@example.com")
    jordan = add_employee(sql, "Jordan Lee")
    casey = add_employee(sql, "Casey Park")
    jordan_doc, casey_doc = add_document(sql, jordan, jane_id), add_document(sql, casey, jane_id)

    # one chat with two questions: Jordan's document, then both
    first = uuid.uuid4()
    ask(client, jane, "What did the handover cover?", first, document_ids=[jordan_doc])
    ask(client, jane, "And the piles?", first, document_ids=[jordan_doc, casey_doc])
    # a second chat with Jordan's document
    ask(client, jane, "More on the handover", uuid.uuid4(), document_ids=[jordan_doc])
    # a chat that was stopped mid-reply
    reply[:] = [{"type": "token", "content": "Half"}]
    ask(client, jane, "Something else", uuid.uuid4())
    # an old chat, outside the 30 days
    old = uuid.uuid4()
    ask(client, jane, "Old question", old)
    sql(
        "UPDATE chat_messages SET created_at = now() - interval '40 days' "
        "WHERE conversation_id = :c",
        c=old,
    )

    data = summary(client, jane).json()
    assert data["conversations"] == 3
    assert data["requests"] == 3  # the stopped reply isn't a request
    assert data["answered"] == 3
    assert data["answered_rate"] == 1
    assert data["used_personas"] == 0  # no persona was picked in these chats
    assert {row["employee_id"] for row in data["personas"]} == {jordan, casey}
    # someone else takes over Casey's private document, so jane can't read it any more and
    # Casey stops being named to her
    login(client, sql, "boss@example.com")
    sql(
        "UPDATE documents SET uploaded_by = :u, confidentiality = 'private' WHERE id = :d",
        u=user_id(sql, "boss@example.com"),
        d=casey_doc,
    )
    assert {row["employee_id"] for row in summary(client, jane).json()["personas"]} == {jordan}
    in_range = sql(
        "SELECT sum(usage_ms) FROM chat_messages WHERE created_at > now() - interval '30 days'"
    ).scalar_one()
    assert data["usage_ms"] == in_range > 0

    assert client.delete(f"/api/chats/{first}", headers=jane).status_code == 204
    assert summary(client, jane).json()["conversations"] == 2


def test_users_see_their_own_usage_and_admins_see_all(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    ask(client, jane, "One", uuid.uuid4())
    ask(client, boss, "Two", uuid.uuid4())
    ask(client, boss, "Three", uuid.uuid4())

    own = summary(client, jane).json()
    assert own["conversations"] == 1
    admin = summary(client, boss).json()
    assert admin["conversations"] == 3
    assert admin["scope"] == "all"
    assert admin["usage_ms"] >= own["usage_ms"]


def test_persona_usage_is_split_by_user(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    jane_id = user_id(sql, "jane@example.com")
    geo, civil = "Geotechnical Engineering Guide", "Civil Engineering Guide"
    geo_id, civil_id = add_persona(sql, geo), add_persona(sql, civil)
    doc = add_document(sql, add_employee(sql, "Source"), jane_id)
    sql("UPDATE documents SET confidentiality = 'public' WHERE id = :d", d=doc)

    chat = uuid.uuid4()
    ask(client, jane, "Piles?", chat, persona_id=geo_id, document_ids=[doc])
    ask(client, jane, "Borings?", chat, persona_id=geo_id, document_ids=[doc])
    ask(client, jane, "Slopes?", uuid.uuid4(), persona_id=geo_id, document_ids=[doc])
    ask(client, jane, "Anything?", uuid.uuid4())  # no persona: not a persona row
    ask(client, boss, "Drainage?", uuid.uuid4(), persona_id=civil_id, document_ids=[doc])
    reply[:] = [{"type": "token", "content": "Half"}]  # stopped: used, but not a request
    ask(client, boss, "Grading?", uuid.uuid4(), persona_id=civil_id, document_ids=[doc])

    stored = (
        sql("SELECT DISTINCT persona_id FROM chat_conversations ORDER BY persona_id")
        .scalars()
        .all()
    )
    assert stored == [geo_id, civil_id, None]

    own = summary(client, jane).json()
    assert own["used_personas"] == 1
    rows = {row["persona"]: row for row in own["persona_users"]}
    assert set(rows) == {geo}
    row = rows[geo]
    assert (row["user"], row["user_id"]) == ("Jane", str(jane_id))
    assert (row["conversations"], row["messages"]) == (2, 6)  # 3 questions, 3 replies
    assert (row["requests"], row["answered"]) == (3, 3)
    assert row["answered_rate"] == 1
    geo_ms = sql(
        "SELECT sum(m.usage_ms) FROM chat_messages m "
        "JOIN chat_conversations c ON c.id = m.conversation_id "
        "WHERE m.role = 'assistant' AND c.persona_id = :p",
        p=geo_id,
    ).scalar_one()
    assert row["usage_ms"] == geo_ms > 0
    assert row["last_used"]

    admin = summary(client, boss).json()
    assert admin["used_personas"] == 2
    by_pair = {(r["persona"], r["user"]): r for r in admin["persona_users"]}
    assert set(by_pair) == {(geo, "Jane"), (civil, "Boss")}
    civil_row = by_pair[civil, "Boss"]
    # the stopped turn's messages still count, but it isn't in the answered rate
    assert (civil_row["conversations"], civil_row["messages"]) == (2, 4)
    assert (civil_row["requests"], civil_row["answered"], civil_row["answered_rate"]) == (1, 1, 1)


def test_persona_names_do_not_define_identity(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    first = add_persona(sql, "Same name")
    second = add_persona(sql, "Same name")
    ask(client, jane, "First", uuid.uuid4(), persona_id=first)
    ask(client, jane, "Second", uuid.uuid4(), persona_id=second)
    ask(client, jane, "Legacy", uuid.uuid4())
    sql("UPDATE chat_conversations SET persona = 'Same name' WHERE persona_id IS NULL")
    data = summary(client, jane).json()
    assert data["used_personas"] == 2
    assert {r["persona_id"] for r in data["persona_users"]} == {first, second}
    sql("UPDATE personas SET name = 'Renamed' WHERE id = :p", p=first)
    rows = summary(client, jane).json()["persona_users"]
    assert {r["persona_id"]: r["persona"] for r in rows} == {first: "Renamed", second: "Same name"}


def test_persona_kind_comes_with_the_name_unless_hidden(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    team = add_persona(sql, "Team Guide")
    solo = add_persona(sql, "Solo Guide", owner=user_id(sql, "jane@example.com"), kind="individual")
    gone = add_persona(sql, "Gone Guide")
    for persona in (team, solo, gone):
        ask(client, jane, "Who signed off?", uuid.uuid4(), persona_id=persona)
    # jane chatted with it, then it was made private, so she can't see it any more
    sql("UPDATE personas SET visibility = 'private' WHERE id = :p", p=gone)

    rows = summary(client, jane).json()["persona_users"]
    assert {r["persona_id"]: (r["persona"], r["persona_kind"]) for r in rows} == {
        team: ("Team Guide", "team"),
        solo: ("Solo Guide", "individual"),
        gone: ("Unavailable persona", None),
    }


def test_topics_count_questions_with_scope_and_date_range(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    chat = uuid.uuid4()
    ask(client, jane, "Why piles?", chat)
    ask(client, jane, "What about footings?", chat)
    ask(client, jane, "Hello", uuid.uuid4())
    ask(client, boss, "Drainage?", uuid.uuid4())
    old = uuid.uuid4()
    ask(client, jane, "Handover?", old)
    sql(
        "UPDATE chat_messages SET created_at = now() - interval '40 days' "
        "WHERE conversation_id = :c",
        c=old,
    )

    assert summary(client, jane).json()["topics"] == [
        {"topic": "Foundation decisions", "conversations": 1, "questions": 2}
    ]
    assert summary(client, boss).json()["topics"] == [
        {"topic": "Foundation decisions", "conversations": 1, "questions": 2},
        {"topic": "Stormwater and drainage", "conversations": 1, "questions": 1},
    ]
    assert len(summary(client, jane, days=90).json()["topics"]) == 2
    client.delete(f"/api/chats/{chat}", headers=jane)
    assert summary(client, jane).json()["topics"] == []
