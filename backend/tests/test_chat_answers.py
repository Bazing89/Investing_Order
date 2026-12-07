from dataclasses import replace

import pytest

from app.api.routes import cloud_chat
from app.api.routes.chat import NO_ANSWER
from app.main import app
from app.services.retrieval import SearchError, Source, get_search
from tests.test_chats import add_document, add_employee, ask, user_id
from tests.test_documents import login

CLAY = "Soft clay by the river, so we used piles."


@pytest.fixture
def headers(client, sql) -> dict:
    return login(client, sql, "reader@example.com")


@pytest.fixture
def source(sql, headers) -> Source:
    bob = add_employee(sql, "Bob Reynolds")
    doc = add_document(sql, bob, user_id(sql, "reader@example.com"))
    return Source(1, 0.9, doc, "a.md", "Risks", CLAY, "Bob Reynolds")


@pytest.fixture
def sent(reply, monkeypatch) -> list:
    """What the model is sent: one request body per call."""
    bodies, fake = [], cloud_chat.chat

    async def spy(body, settings):
        bodies.append(body)
        return await fake(body, settings)

    monkeypatch.setattr(cloud_chat, "chat", spy)
    return bodies


def found(result: list[Source] | Exception) -> None:
    """The search returns these sources, or raises this error."""

    async def search(user, question, employee_id, persona_id=None):
        if isinstance(result, Exception):
            raise result
        return result

    app.dependency_overrides[get_search] = lambda: search


def saved(sql) -> list:
    return sql("SELECT role, status FROM chat_messages ORDER BY id").all()


def test_a_supported_question_is_answered_from_its_sources(client, sql, headers, source, sent):
    found([source])

    response = ask(client, headers, "Why piles?")

    assert '"answered": true' in response.text and '"filename": "a.md"' in response.text
    [body] = sent
    assert "Employee: Bob Reynolds" in body.context and CLAY in body.context
    assert saved(sql) == [("user", "complete"), ("assistant", "complete")]


def test_weak_sources_get_the_no_answer_reply_without_the_model(client, sql, headers, source, sent):
    found([replace(source, score=0.2)])

    response = ask(client, headers, "What did the client say?")

    assert '"answered": false' in response.text and NO_ANSWER in response.text
    assert sent == []
    assert saved(sql) == [("user", "complete"), ("assistant", "no_answer")]


@pytest.mark.parametrize("failure", ["search", "model"])
def test_failures_are_saved_as_errors_not_answers(
    client, sql, headers, source, reply, sent, failure
):
    if failure == "search":
        found(SearchError("Document search is unavailable, try again later"))
    else:
        found([source])
        reply[:] = [{"type": "token", "content": "Part"}, {"type": "error", "message": "x"}]

    response = ask(client, headers, "Why piles?")

    assert '"type": "error"' in response.text and '"type": "done"' not in response.text
    assert len(sent) == (0 if failure == "search" else 1)
    assert saved(sql) == [("user", "complete"), ("assistant", "error")]
