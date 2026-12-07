import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.api.routes import cloud_chat
from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.main import app
from app.services.ChatStorage import conversations, transcript
from tests.test_documents import login


def ask(client, headers, question, conversation=None, history=(), **extra):
    messages = [*history, {"role": "user", "content": question}]
    body = {"messages": messages, **extra}
    if conversation:
        body["conversation_id"] = str(conversation)
    return client.post("/api/chat", headers=headers, json=body)


def count(sql, table: str) -> int:
    return sql(f"SELECT count(*) FROM {table}").scalar_one()


def user_id(sql, email: str) -> uuid.UUID:
    return sql("SELECT user_id FROM users WHERE email = :e", e=email).scalar_one()


def add_employee(sql, name: str) -> int:
    return sql("INSERT INTO employees (full_name) VALUES (:n) RETURNING id", n=name).scalar_one()


# an indexed document with one section, so attaching it gives the model some text
def add_document(sql, employee: int, uploader: uuid.UUID) -> int:
    document = sql(
        """INSERT INTO documents (employee_id, uploaded_by, filename, title, raw_path, status)
           VALUES (:e, :u, 'a.md', 'A', '/x/a.md', 'indexed') RETURNING id""",
        e=employee,
        u=uploader,
    ).scalar_one()
    sql(
        "INSERT INTO sections (document_id, ordinal, heading, content)"
        " VALUES (:d, 0, 'Foundations', 'Piles went down 40 ft.')",
        d=document,
    )
    return document


# saving, through /api/chat


def test_turns_are_saved_to_the_users_conversation(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    assert ask(client, jane, "Why piles?", chat_id).status_code == 200
    history = [{"role": "user", "content": "Why piles?"}, {"role": "assistant", "content": "x"}]
    assert ask(client, jane, "And the depth?", chat_id, history).status_code == 200

    [summary] = client.get("/api/chats", headers=jane).json()["items"]
    assert summary["id"] == str(chat_id)
    assert summary["title"] == "Why piles?"
    assert summary["message_count"] == 4
    assert summary["model"] == "gpt-chat-latest"

    messages = client.get(f"/api/chats/{chat_id}", headers=jane).json()["messages"]
    assert [(m["role"], m["content"], m["status"]) for m in messages] == [
        ("user", "Why piles?", "complete"),
        ("assistant", "Because clay.", "complete"),
        ("user", "And the depth?", "complete"),
        ("assistant", "Because clay.", "complete"),
    ]
    assert messages[1]["message_id"] is not None
    topic = sql("SELECT topic FROM chat_messages WHERE role = 'user' ORDER BY id LIMIT 1")
    assert topic.scalar_one() == "Foundation decisions"

    url = f"/api/chats/{chat_id}"
    assert client.patch(url, headers=jane, json={"title": "  Piles  "}).json()["title"] == "Piles"
    assert client.patch(url, headers=jane, json={"title": "   "}).status_code == 422


def test_without_a_conversation_id_each_question_is_its_own_chat(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    ask(client, jane, "Why piles?")
    ask(client, jane, "Why clay?")
    assert count(sql, "chat_conversations") == 2


def test_search_matches_titles_and_messages_with_private_paginated_results(client, sql, reply):
    jane = login(client, sql, "search-jane@example.com")
    bob = login(client, sql, "search-bob@example.com")
    first, second = uuid.uuid4(), uuid.uuid4()
    ask(client, jane, "Bridge footing", first)
    ask(client, jane, "Bridge follow-up", first)
    # The matching text is now only in saved messages, not the title.
    client.patch(f"/api/chats/{first}", headers=jane, json={"title": "Site notes"})
    ask(client, jane, "Other question", second)
    client.patch(f"/api/chats/{second}", headers=jane, json={"title": "BRIDGE budget 50%_"})
    ask(client, bob, "Bridge private", uuid.uuid4())

    page = client.get("/api/chats", headers=jane, params={"q": " bridge ", "limit": 1}).json()
    assert len(page["items"]) == 1 and page["next_cursor"]
    following = client.get(
        "/api/chats",
        headers=jane,
        params={"q": "bridge", "limit": 1, "before": page["next_cursor"]},
    ).json()
    assert {item["id"] for item in page["items"] + following["items"]} == {str(first), str(second)}
    assert following["next_cursor"] is None
    literal = client.get("/api/chats", headers=jane, params={"q": "%_"}).json()
    assert [item["id"] for item in literal["items"]] == [str(second)]
    assert client.get("/api/chats", headers=jane, params={"q": "missing"}).json()["items"] == []


def test_nothing_is_saved_when_history_is_off(client, sql, reply, test_database_url) -> None:
    settings = Settings(database_url=test_database_url, chat_history_enabled=False)
    app.dependency_overrides[get_settings] = lambda: settings
    jane = login(client, sql, "jane@example.com")
    response = ask(client, jane, "Why piles?", uuid.uuid4())
    assert response.status_code == 200 and '"clay."' in response.text
    assert count(sql, "chat_conversations") == 0


def test_someone_elses_conversation_is_404_before_the_model(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    chat_id = uuid.uuid4()
    ask(client, jane, "Why piles?", chat_id)

    assert ask(client, bob, "Let me in", chat_id).status_code == 404
    assert count(sql, "chat_messages") == 2


def test_a_provider_error_is_saved_without_its_message(client, sql, reply) -> None:
    reply[:] = [{"type": "token", "content": "Part"}, {"type": "error", "message": "key sk-123"}]
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    ask(client, jane, "Why piles?", chat_id)
    _, answer = client.get(f"/api/chats/{chat_id}", headers=jane).json()["messages"]
    assert (answer["content"], answer["status"]) == ("Part", "error")
    assert count(sql, "chat_messages WHERE content LIKE '%sk-123%'") == 0


def test_a_reply_that_never_finishes_is_saved_as_cancelled(client, sql, reply) -> None:
    reply[:] = [{"type": "token", "content": "Half an ans"}]
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    ask(client, jane, "Why piles?", chat_id)
    _, answer = client.get(f"/api/chats/{chat_id}", headers=jane).json()["messages"]
    assert (answer["content"], answer["status"]) == ("Half an ans", "cancelled")


def test_a_missing_api_key_still_saves_the_question(client, sql, reply, monkeypatch) -> None:
    async def no_key(body, settings):
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY is not set")

    monkeypatch.setattr(cloud_chat, "chat", no_key)
    jane = login(client, sql, "jane@example.com")
    assert ask(client, jane, "Why piles?", uuid.uuid4()).status_code == 500
    statuses = sql("SELECT role, status FROM chat_messages ORDER BY id").all()
    assert statuses == [("user", "complete"), ("assistant", "error")]


def test_a_failed_save_never_breaks_the_chat(client, sql, reply, monkeypatch) -> None:
    def broken(question):
        raise RuntimeError("database fell over")

    monkeypatch.setattr(transcript, "classify", broken)
    jane = login(client, sql, "jane@example.com")
    response = ask(client, jane, "Why piles?", uuid.uuid4())
    assert response.status_code == 200 and '"clay."' in response.text
    # nothing half-written, and the empty conversation stays out of the list
    assert count(sql, "chat_messages") == 0
    assert client.get("/api/chats", headers=jane).json()["items"] == []


@pytest.mark.parametrize("existing", [False, True])
def test_a_failed_claim_still_answers_without_saving(client, sql, reply, monkeypatch, existing):
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    if existing:
        ask(client, jane, "First question", chat_id)
    before = count(sql, "chat_messages")
    monkeypatch.setattr(conversations, "claim", AsyncMock(side_effect=RuntimeError("write failed")))
    response = ask(client, jane, "Why piles?", chat_id)
    assert response.status_code == 200 and '"clay."' in response.text
    assert count(sql, "chat_messages") == before


def test_a_failed_claim_still_checks_ownership_before_the_model(client, sql, reply, monkeypatch):
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    chat_id = uuid.uuid4()
    ask(client, jane, "Why piles?", chat_id)
    monkeypatch.setattr(conversations, "claim", AsyncMock(side_effect=RuntimeError("write failed")))
    model = AsyncMock()
    monkeypatch.setattr(cloud_chat, "chat", model)
    assert ask(client, bob, "Let me in", chat_id).status_code == 404
    model.assert_not_called()
    assert count(sql, "chat_messages") == 2


def test_a_failed_ownership_lookup_stops_before_the_model(client, sql, reply, monkeypatch):
    jane = login(client, sql, "jane@example.com")
    monkeypatch.setattr(conversations, "claim", AsyncMock(side_effect=RuntimeError("write failed")))

    def unavailable_sessions():
        raise RuntimeError("read failed")

    app.dependency_overrides[get_sessionmaker] = lambda: unavailable_sessions
    model = AsyncMock()
    monkeypatch.setattr(cloud_chat, "chat", model)
    assert ask(client, jane, "Why piles?", uuid.uuid4()).status_code == 503
    model.assert_not_called()


# usage time


def test_usage_time_counts_replies_and_short_gaps_but_not_breaks(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    ask(client, jane, "First", chat_id)
    first = sql("SELECT duration_ms, usage_ms FROM chat_messages WHERE role = 'assistant'").one()
    assert first.duration_ms is not None
    assert first.usage_ms == first.duration_ms  # the first question has no reading time

    # 2 minutes reading the reply and typing the next question: counted
    sql("UPDATE chat_conversations SET updated_at = now() - interval '2 minutes'")
    ask(client, jane, "Second", chat_id)
    # an hour away is a break (the idle limit is 5 minutes): not counted
    sql("UPDATE chat_conversations SET updated_at = now() - interval '1 hour'")
    ask(client, jane, "Third", chat_id)

    usage = sql(
        "SELECT usage_ms, duration_ms FROM chat_messages WHERE role = 'assistant' ORDER BY id"
    ).all()
    assert 120_000 <= usage[1].usage_ms - usage[1].duration_ms < 125_000
    assert usage[2].usage_ms == usage[2].duration_ms

    chat = client.get(f"/api/chats/{chat_id}", headers=jane).json()
    assert chat["usage_ms"] == sum(row.usage_ms for row in usage)


# history endpoints


def test_history_needs_login(client) -> None:
    assert client.get("/api/chats").status_code == 401


def test_list_is_newest_first_and_pages_without_repeats(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    ids = [uuid.uuid4() for _ in range(3)]
    for number, chat_id in enumerate(ids):
        ask(client, jane, f"Question {number}", chat_id)

    first = client.get("/api/chats?limit=2", headers=jane).json()
    assert [c["id"] for c in first["items"]] == [str(ids[2]), str(ids[1])]
    second = client.get(f"/api/chats?limit=2&before={first['next_cursor']}", headers=jane).json()
    assert [c["id"] for c in second["items"]] == [str(ids[0])]
    assert second["next_cursor"] is None
    assert client.get("/api/chats?before=nonsense", headers=jane).status_code == 422


def test_you_only_see_your_own_chats_even_as_admin(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    chat_id = uuid.uuid4()
    ask(client, jane, "Why piles?", chat_id)

    assert client.get("/api/chats", headers=boss).json()["items"] == []
    assert client.get(f"/api/chats/{chat_id}", headers=boss).status_code == 404
    rename = client.patch(f"/api/chats/{chat_id}", headers=boss, json={"title": "Mine now"})
    assert rename.status_code == 404
    assert client.delete(f"/api/chats/{chat_id}", headers=boss).status_code == 404
    assert count(sql, "chat_conversations") == 1


def test_sources_you_lost_access_to_are_hidden(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    document = add_document(sql, add_employee(sql, "Jordan Lee"), user_id(sql, "jane@example.com"))
    source = {"document_id": document, "filename": "a.md"}
    reply.insert(0, {"type": "metadata", "sources": [source]})
    chat_id = uuid.uuid4()
    ask(client, jane, "Why piles?", chat_id, document_ids=[document])

    question, answer = client.get(f"/api/chats/{chat_id}", headers=jane).json()["messages"]
    assert question["document_ids"] == [document]
    assert answer["sources"][0]["filename"] == "a.md"

    sql("UPDATE documents SET uploaded_by = NULL")  # jane can no longer read it
    question, answer = client.get(f"/api/chats/{chat_id}", headers=jane).json()["messages"]
    assert question["document_ids"] == [] and answer["sources"] == []
    assert answer["content"] == "Because clay."


def test_a_summary_is_hidden_once_you_lose_access_to_any_of_its_documents(
    client, sql, reply
) -> None:
    jane = login(client, sql, "jane@example.com")
    jordan, uploader = add_employee(sql, "Jordan Lee"), user_id(sql, "jane@example.com")
    kept, revoked = add_document(sql, jordan, uploader), add_document(sql, jordan, uploader)
    section = {"document_id": kept, "document_ids": [kept], "filename": "a.md"}
    summary = {
        "document_id": kept,
        "document_ids": [kept, revoked],
        "filename": "Summary: a.md, b.md",
        "section": "Summary, level 1",
    }
    # saved before document_ids were kept: a section that just happens to be headed "Summary..."
    older = {"document_id": kept, "filename": "c.md", "section": "Summary of Findings"}
    reply.insert(0, {"type": "metadata", "sources": [section, summary, older]})
    chat_id = uuid.uuid4()
    ask(client, jane, "Why piles?", chat_id)

    shown = client.get(f"/api/chats/{chat_id}", headers=jane).json()["messages"][1]["sources"]
    assert [s["filename"] for s in shown] == ["a.md", "Summary: a.md, b.md", "c.md"]

    sql("UPDATE documents SET uploaded_by = NULL WHERE id = :d", d=revoked)
    shown = client.get(f"/api/chats/{chat_id}", headers=jane).json()["messages"][1]["sources"]
    assert [s["filename"] for s in shown] == ["a.md", "c.md"]


def test_delete_one_all_and_account_deletion(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    first = uuid.uuid4()
    ask(client, jane, "One", first)
    ask(client, jane, "Two", uuid.uuid4())
    ask(client, bob, "Three", uuid.uuid4())

    assert client.delete(f"/api/chats/{first}", headers=jane).status_code == 204
    assert count(sql, "chat_messages") == 4  # its messages went with it
    assert client.delete("/api/chats", headers=jane).status_code == 204
    assert count(sql, "chat_conversations") == 1  # only bob's is left
    sql("DELETE FROM users WHERE email = 'bob@example.com'")
    assert count(sql, "chat_conversations") == 0
