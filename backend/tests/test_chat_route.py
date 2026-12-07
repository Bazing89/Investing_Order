import json
import uuid

import pytest
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy import create_engine, text

from app.api.routes import chat, cloud_chat
from app.core.config import Settings, get_settings
from app.main import app
from app.services.ChatStorage import conversations
from app.services.retrieval import SearchError, Source, get_search
from tests.test_chats import add_document, add_employee, ask, user_id
from tests.test_documents import login
from tests.test_personas import add_persona


# replaces the model like the reply fixture does, and also records what it was sent
@pytest.fixture
def model_input(reply, monkeypatch) -> list:
    calls = []

    async def fake_chat(body, settings):
        calls.append({"messages": [m.model_dump() for m in body.messages], "context": body.context})

        async def stream():
            for event in reply:
                yield f"data: {json.dumps(event)}\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    monkeypatch.setattr(cloud_chat, "chat", fake_chat)
    return calls


# settings for one test, on top of the pinned ones the reply fixture uses
def use_settings(**changes) -> None:
    settings = app.dependency_overrides[get_settings]().model_copy(update=changes)
    app.dependency_overrides[get_settings] = lambda: settings


def events(response) -> list[dict]:
    return [json.loads(line[6:]) for line in response.text.splitlines() if line]


def assert_attachment_stream(response, sql, expected_reply) -> None:
    conversation_id, message_id = sql(
        "SELECT conversation_id, message_id FROM chat_messages WHERE role = 'assistant'"
    ).one()
    assert events(response) == [
        {
            "type": "metadata",
            "conversation_id": str(conversation_id),
            "message_id": str(message_id),
            "answered": True,
            "sources": [],
        },
        *expected_reply,
    ]


def own_document(client, sql, email: str = "jane@example.com") -> tuple[dict, int]:
    headers = login(client, sql, email)
    doc = add_document(sql, add_employee(sql, "Jordan Lee"), user_id(sql, email))
    return headers, doc


# a document of this user's with one section of the given text
def document_with(sql, email: str, filename: str, content: str, status: str = "indexed") -> int:
    doc = sql(
        """INSERT INTO documents (employee_id, uploaded_by, filename, title, raw_path, status)
           VALUES (:e, :u, :f, :f, :f, :s) RETURNING id""",
        e=add_employee(sql, "Sue"),
        u=user_id(sql, email),
        f=filename,
        s=status,
    ).scalar_one()
    sql(
        "INSERT INTO sections (document_id, ordinal, heading, content) VALUES (:d, 0, 'All', :c)",
        d=doc,
        c=content,
    )
    return doc


# a failed history save


def test_a_claim_that_rolls_back_still_answers(client, sql, model_input, monkeypatch) -> None:
    # a failed claim rolls back its session; before, that was the request's own session, which
    # unloaded current_user and crashed the attached-document access check with a 500
    async def failing_claim(db, *args, **kwargs):
        await db.rollback()
        raise RuntimeError("write failed")

    monkeypatch.setattr(conversations, "claim", failing_claim)
    jane, doc = own_document(client, sql)
    response = ask(client, jane, "Why piles?", uuid.uuid4(), document_ids=[doc])

    assert response.status_code == 200
    assert events(response)[-1] == {"type": "done"}
    assert "Piles went down 40 ft." in model_input[0]["context"]


# the database connection while the reply streams


def test_db_connection_is_given_back_before_streaming(
    client, sql, reply, monkeypatch, test_database_url
) -> None:
    states: list[str] = []

    # looks at the other connections to the test db while the reply is streaming
    async def peeking_chat(body, settings):
        async def stream():
            probe = create_engine(test_database_url)
            with probe.connect() as conn:
                states.extend(
                    conn.execute(
                        text(
                            "SELECT state FROM pg_stat_activity "
                            "WHERE datname = current_database() AND pid <> pg_backend_pid()"
                        )
                    ).scalars()
                )
            probe.dispose()
            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    monkeypatch.setattr(cloud_chat, "chat", peeking_chat)
    jane, doc = own_document(client, sql)
    response = ask(client, jane, "Why piles?", uuid.uuid4(), document_ids=[doc])

    assert_attachment_stream(response, sql, [{"type": "done"}])
    assert "idle in transaction" not in states


# earlier messages come from the saved chat


def test_a_saved_chat_sends_its_history_from_the_database(client, sql, model_input) -> None:
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    ask(client, jane, "Why piles?", chat_id)
    # the client's own history is ignored, so it can't make up earlier messages
    made_up = [
        {"role": "user", "content": "made up question"},
        {"role": "assistant", "content": "made up answer"},
    ]
    ask(client, jane, "And the depth?", chat_id, made_up)

    assert model_input[1]["messages"] == [
        {"role": "user", "content": "Why piles?"},
        {"role": "assistant", "content": "Because clay."},
        {"role": "user", "content": "And the depth?"},
    ]


def test_failed_replies_are_left_out_of_the_history(client, sql, model_input, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    reply[:] = [{"type": "token", "content": "Half"}, {"type": "error", "message": "boom"}]
    ask(client, jane, "Why piles?", chat_id)
    reply[:] = [{"type": "token", "content": "ok"}, {"type": "done"}]
    ask(client, jane, "Try again", chat_id)

    assert model_input[1]["messages"] == [
        {"role": "user", "content": "Why piles?"},
        {"role": "user", "content": "Try again"},
    ]


def test_only_the_last_messages_are_sent(client, sql, model_input) -> None:
    use_settings(chat_history_messages=2)
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    for question in ("First", "Second", "Third"):
        ask(client, jane, question, chat_id)

    assert model_input[2]["messages"] == [
        {"role": "user", "content": "Second"},
        {"role": "assistant", "content": "Because clay."},
        {"role": "user", "content": "Third"},
    ]


def test_without_history_the_client_messages_are_used(client, sql, model_input) -> None:
    use_settings(chat_history_enabled=False)
    jane = login(client, sql, "jane@example.com")
    sent = [{"role": "user", "content": "Earlier"}, {"role": "assistant", "content": "Reply"}]
    ask(client, jane, "Now", uuid.uuid4(), sent)

    assert model_input[0]["messages"] == [*sent, {"role": "user", "content": "Now"}]


def test_old_citation_numbers_are_taken_out_of_earlier_replies(client, sql, model_input) -> None:
    # every turn numbers its sources from 1 again, so last turn's [2] would mislead the model
    use_settings(chat_history_enabled=False)
    jane = login(client, sql, "jane@example.com")
    sent = [
        {"role": "user", "content": "What is [1] here?"},
        {
            "role": "assistant",
            "content": "Clay is soft [1][2]. Use `arr[1]`. See [docs](http://x.test) and [3]: y",
        },
    ]
    ask(client, jane, "Now", uuid.uuid4(), sent)

    # code and links keep their brackets
    assert model_input[0]["messages"][:2] == [
        {"role": "user", "content": "What is [1] here?"},
        {
            "role": "assistant",
            "content": "Clay is soft. Use `arr[1]`. See [docs](http://x.test) and [3]: y",
        },
    ]


def test_a_saved_reply_loses_its_old_citation_numbers_too(client, sql, model_input, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    reply[:] = [{"type": "token", "content": "Soft clay [1].\n```\nx[2]\n```"}, {"type": "done"}]
    ask(client, jane, "Why piles?", chat_id)
    ask(client, jane, "More?", chat_id)

    assert model_input[1]["messages"][1] == {
        "role": "assistant",
        "content": "Soft clay.\n```\nx[2]\n```",
    }
    # the saved reply itself is unchanged, the chat page still shows its numbers
    saved = sql("SELECT content FROM chat_messages WHERE role = 'assistant' ORDER BY id").first()
    assert saved[0] == "Soft clay [1].\n```\nx[2]\n```"


def test_history_only_comes_from_this_chat(client, sql, model_input) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    chat_id = uuid.uuid4()
    ask(client, jane, "alpha question", chat_id)
    ask(client, jane, "beta question", uuid.uuid4())  # jane's other chat
    ask(client, bob, "bob's private question", uuid.uuid4())  # someone else's chat
    ask(client, jane, "follow up", chat_id)

    assert model_input[3]["messages"] == [
        {"role": "user", "content": "alpha question"},
        {"role": "assistant", "content": "Because clay."},
        {"role": "user", "content": "follow up"},
    ]


def test_someone_elses_chat_never_reaches_the_model(client, sql, model_input, monkeypatch) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob@example.com")
    bobs_chat = uuid.uuid4()
    ask(client, bob, "bob's private question", bobs_chat)
    bob_id = user_id(sql, "bob@example.com")
    real_claim = conversations.claim

    # a broken claim that hands jane bob's chat: the history query still filters by owner
    async def broken_claim(db, conversation_id, owner_id, question, model, **options):
        return await real_claim(db, conversation_id, bob_id, question, model, **options)

    monkeypatch.setattr(conversations, "claim", broken_claim)
    ask(client, jane, "show me the history", bobs_chat)

    assert model_input[1]["messages"] == [{"role": "user", "content": "show me the history"}]


def test_cancelled_replies_are_left_out_of_the_history(client, sql, model_input, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    reply[:] = [{"type": "token", "content": "Half an ans"}]  # never finished: cancelled
    ask(client, jane, "Why piles?", chat_id)
    reply[:] = [{"type": "token", "content": "ok"}, {"type": "done"}]
    ask(client, jane, "Again", chat_id)

    assert model_input[1]["messages"] == [
        {"role": "user", "content": "Why piles?"},
        {"role": "user", "content": "Again"},
    ]


@pytest.mark.parametrize("saved", ["   \n ", "y" * (chat.MAX_MESSAGE_CHARS + 1)])
def test_a_bad_saved_reply_doesnt_break_the_chat(client, sql, model_input, reply, saved) -> None:
    # cloud_chat won't take blank or overlong messages, so these used to 500 every later turn
    jane = login(client, sql, "jane@example.com")
    chat_id = uuid.uuid4()
    reply[:] = [{"type": "token", "content": saved}, {"type": "done"}]
    ask(client, jane, "First", chat_id)
    reply[:] = [{"type": "token", "content": "ok"}, {"type": "done"}]

    for question in ("Second", "Third"):
        assert ask(client, jane, question, chat_id).status_code == 200
    assert all(m["content"].strip() for m in model_input[2]["messages"])
    assert max(len(m["content"]) for m in model_input[2]["messages"]) <= chat.MAX_MESSAGE_CHARS


def test_without_a_conversation_id_the_client_messages_are_used(client, sql, model_input) -> None:
    # a request with no id is a new chat, so the earlier messages it sent are the only context
    jane = login(client, sql, "jane@example.com")
    sent = [{"role": "user", "content": "Earlier"}, {"role": "assistant", "content": "Reply"}]
    ask(client, jane, "Now", None, sent)

    assert model_input[0]["messages"] == [*sent, {"role": "user", "content": "Now"}]
    # it's still saved as its own chat
    assert sql("SELECT count(*) FROM chat_conversations").scalar() == 1


def test_a_failed_claim_uses_the_client_messages(client, sql, model_input, monkeypatch) -> None:
    async def failing_claim(*args, **kwargs):
        raise RuntimeError("write failed")

    monkeypatch.setattr(conversations, "claim", failing_claim)
    jane = login(client, sql, "jane@example.com")
    sent = [{"role": "user", "content": "Earlier"}, {"role": "assistant", "content": "Reply"}]
    ask(client, jane, "Now", uuid.uuid4(), sent)

    assert model_input[0]["messages"] == [*sent, {"role": "user", "content": "Now"}]


@pytest.mark.parametrize("history_on", [True, False])
def test_a_long_chat_is_accepted_and_trimmed(client, sql, model_input, history_on) -> None:
    # the frontend sends the whole chat; only the last few earlier messages go to the model
    use_settings(chat_history_enabled=history_on)
    jane = login(client, sql, "jane@example.com")
    sent = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"message {i}"}
        for i in range(150)
    ]
    response = ask(client, jane, "Now", uuid.uuid4(), sent)

    assert response.status_code == 200
    expected_earlier = sent[-10:] if not history_on else []  # a new saved chat has no history
    assert model_input[0]["messages"] == [*expected_earlier, {"role": "user", "content": "Now"}]


def test_history_setting_is_capped_at_99() -> None:
    # cloud_chat takes 100 messages and the new question is one of them
    with pytest.raises(ValidationError):
        Settings(chat_history_messages=100)


# the database connection during the claim


def test_the_claim_doesnt_hold_the_request_connection(
    client, sql, model_input, monkeypatch, test_database_url
) -> None:
    states: list[str] = []
    real_claim = conversations.claim

    # looks at the other connections right before the claim runs
    async def peeking_claim(*args, **kwargs):
        probe = create_engine(test_database_url)
        with probe.connect() as conn:
            states.extend(
                conn.execute(
                    text(
                        "SELECT state FROM pg_stat_activity "
                        "WHERE datname = current_database() AND pid <> pg_backend_pid()"
                    )
                ).scalars()
            )
        probe.dispose()
        return await real_claim(*args, **kwargs)

    monkeypatch.setattr(conversations, "claim", peeking_claim)
    jane = login(client, sql, "jane@example.com")
    assert ask(client, jane, "Why piles?", uuid.uuid4()).status_code == 200
    # before, the login check's transaction stayed open, so each chat held two connections
    assert "idle in transaction" not in states


# search results


def test_search_results_respect_the_context_limit(client, sql, model_input) -> None:
    use_settings(max_context_chars=1000)
    sources = [
        Source(rank, 0.9, rank, f"s{rank}.md", "S", "z" * 5000, "Jane") for rank in (1, 2, 3)
    ]

    async def search(user, question, employee_id, persona_id=None):
        return sources

    app.dependency_overrides[get_search] = lambda: search
    jane = login(client, sql, "jane@example.com")
    ask(client, jane, "Why piles?", uuid.uuid4())

    assert 0 < len(model_input[0]["context"]) <= 1000


def test_each_search_result_starts_with_the_number_the_chat_page_shows(
    client, sql, model_input
) -> None:
    sources = [Source(rank, 0.9, rank, f"s{rank}.md", "S", "text", "Jane") for rank in (1, 2)]

    async def search(user, question, employee_id, persona_id=None):
        return sources

    app.dependency_overrides[get_search] = lambda: search
    jane = login(client, sql, "jane@example.com")
    ask(client, jane, "Why piles?", uuid.uuid4())

    context = model_input[0]["context"]
    assert "[1] Source: s1.md / S\nEmployee: Jane" in context
    assert "[2] Source: s2.md / S" in context


# attached documents


def test_a_big_document_gets_the_room_a_small_one_leaves(client, sql, model_input) -> None:
    use_settings(max_context_chars=2000)
    jane = login(client, sql, "jane@example.com")
    big = document_with(sql, "jane@example.com", "big.pdf", "x" * 30000)
    small = document_with(sql, "jane@example.com", "small.pdf", "the small one")
    ask(client, jane, "Summarize", uuid.uuid4(), document_ids=[big, small])

    context = model_input[0]["context"]
    # the small one is whole, the big one gets everything else, and the limit holds
    assert "Source: small.pdf / All\nthe small one" in context
    assert "x" * 1900 in context
    assert len(context) == 2000


# Context budget boundary cases


@pytest.mark.parametrize("sizes", [[5000], [10, 5000], [3000, 3000, 7, 9000], [1] * 10])
def test_the_joined_text_never_goes_over_the_limit(sizes) -> None:
    texts = ["x" * size for size in sizes]
    assert len("\n\n".join(chat.fit_to_budget(texts, 1000))) <= 1000


def test_attached_documents_you_cant_read_are_404(client, sql, model_input) -> None:
    jane = login(client, sql, "jane@example.com")
    login(client, sql, "bob@example.com")
    mine = document_with(sql, "jane@example.com", "mine.pdf", "my text")
    bobs = document_with(sql, "bob@example.com", "bobs.pdf", "bob's private text")
    # someone else's private doc, a missing id, and a readable one next to a hidden one
    for ids in ([bobs], [999999], [mine, bobs]):
        response = ask(client, jane, "What does it say?", uuid.uuid4(), document_ids=ids)
        assert response.status_code == 404
        assert response.json()["detail"] == "Document not found"
    assert model_input == []


def test_unprocessed_attached_documents_skip_the_model(client, sql, model_input) -> None:
    jane = login(client, sql, "jane@example.com")
    doc = document_with(sql, "jane@example.com", "new.pdf", "not read yet", status="uploaded")
    chat_id, asked = uuid.uuid4(), []
    search_finds(asked, doc, score=0.9)
    response = ask(client, jane, "What does it say?", chat_id, document_ids=[doc])

    # even with search on: the question is about a file the model can't read yet
    assert events(response) == [{"type": "error", "message": chat.NOT_PROCESSED}]
    assert model_input == [] and asked == []
    statuses = sql("SELECT role, status FROM chat_messages ORDER BY id").all()
    assert statuses == [("user", "complete"), ("assistant", "error")]


def test_only_documents_the_model_read_are_sources(client, sql, model_input) -> None:
    jane = login(client, sql, "jane@example.com")
    ready = document_with(sql, "jane@example.com", "ready.pdf", "read this")
    pending = document_with(sql, "jane@example.com", "new.pdf", "not yet", status="processing")
    ask(client, jane, "Summarize", uuid.uuid4(), document_ids=[ready, pending])

    assert "ready.pdf" in model_input[0]["context"]
    rows = dict(sql("SELECT role, document_ids FROM chat_messages").all())
    # the question remembers both attachments, the answer only lists what the model read
    assert sorted(rows["user"]) == sorted([ready, pending])
    assert rows["assistant"] == [ready]


# a search that finds one section of `document`, and records which persona it searched
def search_finds(asked: list, document: int, score: float, text: str = "Soft clay.") -> None:
    async def fake_search(user, question, employee_id, persona_id=None):
        asked.append(persona_id)
        return [Source(1, score, document, "found.md", "Risks", text, "Ana")]

    app.dependency_overrides[get_search] = lambda: fake_search


def test_each_source_carries_an_excerpt_and_a_saved_chat_keeps_it(client, sql, model_input) -> None:
    jane = login(client, sql, "jane@example.com")
    found = document_with(sql, "jane@example.com", "found.md", "## Risks\n**Soft** clay.")
    search_finds([], found, score=0.9, text="## Risks\n**Soft** clay.")
    chat_id = uuid.uuid4()
    response = ask(client, jane, "Why piles?", chat_id)

    # plain text, without the heading the preview already shows
    assert events(response)[0]["sources"][0]["excerpt"] == "Soft clay."
    saved = client.get(f"/api/chats/{chat_id}", headers=jane).json()["messages"][1]
    assert saved["sources"][0]["excerpt"] == "Soft clay."


def test_a_long_excerpt_is_cut_at_a_word() -> None:
    # the 280th character falls inside "placement", so a plain slice would end "Fill place"
    text = "Fill placement varied widely. " * 20
    cut = chat.excerpt(text)

    assert cut.endswith("widely. Fill…")
    assert text.startswith(cut[:-1])


def test_an_excerpt_only_drops_a_whole_heading() -> None:
    assert chat.excerpt("Risks: soft clay.", "Risks") == "soft clay."
    assert chat.excerpt("Budgeted amounts were tight.", "Budget") == "Budgeted amounts were tight."


def test_old_citations_stay_in_code_indented_inside_a_list() -> None:
    reply = "- item\n\n  ```\n  a[1]\n  ```\nok [1]"

    assert chat.without_citations(reply) == "- item\n\n  ```\n  a[1]\n  ```\nok"


def test_attached_documents_add_to_the_personas_sources(client, sql, model_input) -> None:
    jane = login(client, sql, "jane@example.com")
    mine = document_with(sql, "jane@example.com", "mine.pdf", "my own notes")
    found = document_with(sql, "jane@example.com", "found.md", "Soft clay.")
    persona, asked = add_persona(sql, "Ana"), []
    search_finds(asked, found, score=0.9)
    response = ask(
        client, jane, "Why piles?", uuid.uuid4(), persona_id=persona, document_ids=[mine]
    )

    # the persona is still searched, and the model gets both, the attached document first
    assert asked == [persona]
    context = model_input[0]["context"]
    assert context.index("my own notes") < context.index("Soft clay.")
    assert [s["filename"] for s in events(response)[0]["sources"]] == ["found.md"]
    rows = dict(sql("SELECT role, document_ids FROM chat_messages").all())
    assert rows["user"] == [mine]
    assert rows["assistant"] == [mine, found]


def test_a_chat_without_a_persona_reads_only_its_attachments(
    client, sql, model_input, reply
) -> None:
    jane = login(client, sql, "jane@example.com")
    mine = document_with(sql, "jane@example.com", "mine.pdf", "my own notes")
    other = document_with(sql, "jane@example.com", "other.md", "Soft clay.")
    asked = []
    search_finds(asked, other, score=0.9)
    response = ask(client, jane, "Summarize this file", uuid.uuid4(), document_ids=[mine])

    # summarizing one file doesn't pull in other documents: no search, no sources event
    assert asked == []
    assert_attachment_stream(response, sql, reply)
    assert "my own notes" in model_input[0]["context"]
    assert "Soft clay." not in model_input[0]["context"]
    rows = dict(sql("SELECT role, document_ids FROM chat_messages").all())
    assert rows["assistant"] == [mine]


def test_a_chat_with_one_employee_still_searches_their_documents(client, sql, model_input) -> None:
    jane = login(client, sql, "jane@example.com")
    mine = document_with(sql, "jane@example.com", "mine.pdf", "my own notes")
    found = document_with(sql, "jane@example.com", "found.md", "Soft clay.")
    bob, asked = add_employee(sql, "Bob"), []

    async def records_employee(user, question, employee_id, persona_id=None):
        asked.append(employee_id)
        return [Source(1, 0.9, found, "found.md", "Risks", "Soft clay.", "Bob")]

    app.dependency_overrides[get_search] = lambda: records_employee
    ask(client, jane, "Why piles?", uuid.uuid4(), employee_id=bob, document_ids=[mine])

    # choosing an employee is like choosing a persona: their documents are searched too
    assert asked == [bob]
    context = model_input[0]["context"]
    assert context.index("my own notes") < context.index("Soft clay.")


def test_attached_documents_answer_when_the_search_finds_nothing(
    client, sql, model_input, reply
) -> None:
    jane = login(client, sql, "jane@example.com")
    mine = document_with(sql, "jane@example.com", "mine.pdf", "my own notes")
    other = document_with(sql, "jane@example.com", "other.md", "Soft clay.")
    persona, asked = add_persona(sql, "Ana"), []
    search_finds(asked, other, score=0.1)  # under the cutoff
    response = ask(client, jane, "Summarize", uuid.uuid4(), persona_id=persona, document_ids=[mine])

    # no fixed "couldn't find anything" reply and no sources: the attachment answers alone
    assert asked == [persona]
    assert_attachment_stream(response, sql, reply)
    assert "my own notes" in model_input[0]["context"]
    assert "Soft clay." not in model_input[0]["context"]
    rows = dict(sql("SELECT role, document_ids FROM chat_messages").all())
    assert rows["assistant"] == [mine]


def test_a_score_right_at_the_cutoff_is_an_answer(client, sql, model_input) -> None:
    jane = login(client, sql, "jane@example.com")
    found = document_with(sql, "jane@example.com", "found.md", "Soft clay.")
    search_finds([], found, score=0.54)  # the cutoff the tests pin
    response = ask(client, jane, "Why piles?", uuid.uuid4())

    assert events(response)[0]["answered"] is True
    assert "Soft clay." in model_input[0]["context"]


def test_attached_and_found_text_share_the_limit(client, sql, model_input) -> None:
    use_settings(max_context_chars=3000)
    jane = login(client, sql, "jane@example.com")
    big = [document_with(sql, "jane@example.com", f"{n}.pdf", n * 30000) for n in "abc"]
    found = document_with(sql, "jane@example.com", "found.md", "y")
    search_finds([], found, score=0.9, text="y" * 30000)
    persona = add_persona(sql, "Ana")
    ask(client, jane, "Summarize", uuid.uuid4(), persona_id=persona, document_ids=big)

    # big attachments can't push the search results or each other out, every part gets a share
    context = model_input[0]["context"]
    assert len(context) <= 3000
    for letter in "abcy":
        assert letter * 600 in context
    rows = dict(sql("SELECT role, document_ids FROM chat_messages").all())
    assert rows["assistant"] == [*big, found]


def test_a_failed_search_still_answers_from_the_attachments(
    client, sql, model_input, reply
) -> None:
    jane = login(client, sql, "jane@example.com")
    mine = document_with(sql, "jane@example.com", "mine.pdf", "my own notes")
    persona = add_persona(sql, "Ana")

    async def failing_search(user, question, employee_id, persona_id=None):
        raise SearchError("Document search is unavailable, try again later")

    app.dependency_overrides[get_search] = lambda: failing_search
    response = ask(client, jane, "Summarize", uuid.uuid4(), persona_id=persona, document_ids=[mine])

    # the file is ready, so the summary doesn't fail with the search (and cites no sources)
    assert_attachment_stream(response, sql, reply)
    assert "my own notes" in model_input[0]["context"]
    statuses = sql("SELECT role, status FROM chat_messages ORDER BY id").all()
    assert statuses == [("user", "complete"), ("assistant", "complete")]
    # without an attachment there's nothing to answer from, so it's still an error
    response = ask(client, jane, "Why piles?", uuid.uuid4(), persona_id=persona)
    assert events(response) == [
        {"type": "error", "message": "Document search is unavailable, try again later"}
    ]


def test_the_reply_cites_only_what_the_model_got(client, sql, model_input) -> None:
    use_settings(max_context_chars=3000)
    jane = login(client, sql, "jane@example.com")
    docs = [document_with(sql, "jane@example.com", f"{n}.md", n) for n in "pqr"]

    async def three_big_sections(user, question, employee_id, persona_id=None):
        return [
            Source(1, 0.9, docs[0], "p.md", "All", "p" * 30000, "Ana"),
            Source(2, 0.8, docs[1], "q.md", "All", "q" * 30000, "Ana"),
            Source(3, 0.7, docs[2], "r.md", "All", "r" * 30000, "Ana"),
        ]

    app.dependency_overrides[get_search] = lambda: three_big_sections
    response = ask(client, jane, "Why piles?", uuid.uuid4())

    # each section gets a share of the limit, and every source the reply cites is in what the
    # model was sent (before, the first big section filled it and the others were still cited)
    context = model_input[0]["context"]
    assert len(context) <= 3000
    cited = [s["filename"] for s in events(response)[0]["sources"]]
    assert cited == ["p.md", "q.md", "r.md"]
    for letter in "pqr":
        assert letter * 600 in context
    rows = dict(sql("SELECT role, document_ids FROM chat_messages").all())
    assert rows["assistant"] == docs


def test_history_off_still_answers_from_what_the_search_found(client, sql, model_input) -> None:
    use_settings(chat_history_enabled=False)
    jane = login(client, sql, "jane@example.com")
    mine = document_with(sql, "jane@example.com", "mine.pdf", "my own notes")
    found = document_with(sql, "jane@example.com", "found.md", "Soft clay.")
    search_finds([], found, score=0.9)
    persona = add_persona(sql, "Ana")

    for attached in ([], [mine]):
        response = ask(
            client, jane, "Why piles?", uuid.uuid4(), persona_id=persona, document_ids=attached
        )
        assert response.status_code == 200
        assert events(response)[0]["sources"][0]["filename"] == "found.md"
    assert "Soft clay." in model_input[-1]["context"]
    assert sql("SELECT count(*) FROM chat_messages").scalar_one() == 0


# bad input is a 422, not a 500


@pytest.mark.parametrize(
    "extra",
    [
        {"document_ids": [0]},
        {"document_ids": [2**63]},
        {"document_ids": list(range(1, 12))},
    ],
)
def test_bad_request_fields_are_422(client, sql, model_input, extra) -> None:
    jane = login(client, sql, "jane@example.com")

    assert ask(client, jane, "Why piles?", **extra).status_code == 422
    assert model_input == []


def test_a_nul_character_is_422(client, sql, model_input) -> None:
    jane = login(client, sql, "jane@example.com")

    assert ask(client, jane, "clay\x00site").status_code == 422
    assert model_input == []
