"""The persona chat agent (app/services/persona_agent.py): the model plans what a persona chat
searches before the usual answer step writes the reply. The planner is scripted and the
search is faked, so nothing here calls Azure."""

import uuid

import pytest
from fastapi import HTTPException
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from app.api.routes import cloud_chat
from app.api.routes.chat import SEARCH_DOWN
from app.core.config import Settings
from app.main import app
from app.services import llm, persona_agent
from app.services.retrieval import SearchError, Source, get_search
from tests.test_chat_route import events, model_input, use_settings  # noqa: F401 (pytest fixture)
from tests.test_chats import ask
from tests.test_documents import login
from tests.test_personas import add_persona

CLAY = Source(1, 0.9, 1, "clay.md", "Soft clay", "Wick drains speed up soft clay.", "Ana")
PILES = Source(1, 0.88, 2, "piles.md", "Piles", "Driven piles stop at rock.", "Ana")
WEAK = Source(1, 0.4, 3, "lunch.md", "Lunch", "Pizza on Fridays.", "Ana")  # below the cutoff
QUESTION = "How do you build on soft clay, and how deep do the piles go?"
REAL_PLANNER = persona_agent.planner  # before conftest's no_search_planning replaces it


class Planner:
    """Stands in for the planning model: each call asks for the next round of searches (none
    left: it stops) and keeps the messages it was sent."""

    def __init__(self, *rounds: list[str]) -> None:
        self.rounds = list(rounds)
        self.sent: list[list] = []
        self.fails: Exception | None = None

    async def ainvoke(self, messages):
        if self.fails:
            raise self.fails
        self.sent.append(messages)
        queries = self.rounds.pop(0) if self.rounds else []
        calls = [
            {"name": "SearchDocuments", "args": {"query": q}, "id": f"call-{len(self.sent)}-{i}"}
            for i, q in enumerate(queries)
        ]
        return AIMessage(content="", tool_calls=calls)


def plans(monkeypatch, *rounds: list[str]) -> Planner:
    planner = Planner(*rounds)
    monkeypatch.setattr(persona_agent, "planner", lambda settings: planner)
    return planner


def searches(found: dict[str, list[Source]]) -> list[tuple]:
    """Search finds these sources for these queries; returns every search, with its user and
    persona."""
    asked = []

    async def fake_search(user, question, employee_id, persona_id=None):
        asked.append((question, user.email, persona_id))
        return found.get(question, [])

    app.dependency_overrides[get_search] = lambda: fake_search
    return asked


def chat_with_ana(client, sql) -> tuple:
    """Bob asks Ana's persona the question. Returns (response, persona)."""
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "Ana")
    return ask(client, bob, QUESTION, uuid.uuid4(), persona_id=persona), persona


def test_it_searches_what_the_planner_asks_and_says_so(
    client,
    sql,
    model_input,  # noqa: F811
    monkeypatch,
) -> None:
    plans(monkeypatch, ["soft clay"], ["pile depth"])
    asked = searches({"soft clay": [CLAY], "pile depth": [PILES]})

    response, persona = chat_with_ana(client, sql)
    sent = events(response)
    assert sent[:2] == [
        {"type": "status", "message": "Searching: soft clay"},
        {"type": "status", "message": "Searching: pile depth"},
    ]
    # every source of every search, numbered across them, then the reply as usual
    assert [(s["rank"], s["filename"]) for s in sent[2]["sources"]] == [
        (1, "clay.md"),
        (2, "piles.md"),
    ]
    assert sent[-1] == {"type": "done"}
    assert "[1] Source: clay.md" in model_input[0]["context"]
    assert "[2] Source: piles.md" in model_input[0]["context"]
    # with bob's access and only this persona, whatever the planner writes
    assert asked == [
        ("soft clay", "bob@example.com", persona),
        ("pile depth", "bob@example.com", persona),
    ]


def test_a_source_found_again_keeps_its_number(client, reply, sql, monkeypatch) -> None:
    use_settings(agent_max_searches=4)  # so the planner sees the second round's results
    planner = plans(monkeypatch, ["clay"], ["clay drains", "piles"])
    searches({"clay": [CLAY], "clay drains": [CLAY], "piles": [PILES]})

    sent = events(chat_with_ana(client, sql)[0])
    assert [s["rank"] for s in sent[3]["sources"]] == [1, 2]
    # the planner sees the start of each result under its number
    second = [m.content for m in planner.sent[1] if m.type == "tool"]
    assert second == ["[1] clay.md / Soft clay (Ana): Wick drains speed up soft clay."]
    third = [m.content for m in planner.sent[2] if m.type == "tool"][1:]
    assert third == [
        "[1] clay.md / Soft clay (Ana): Wick drains speed up soft clay.",
        "[2] piles.md / Piles (Ana): Driven piles stop at rock.",
    ]


def test_searches_stop_at_the_limit(client, reply, sql, monkeypatch) -> None:
    use_settings(agent_max_searches=2)
    planner = plans(monkeypatch, ["a", "b", "c"], ["d"])
    asked = searches({"a": [CLAY]})

    chat_with_ana(client, sql)
    assert [q for q, _, _ in asked] == ["a", "b"]
    assert len(planner.sent) == 1  # out of searches, so it isn't asked again


def test_a_search_below_the_cutoff_finds_nothing(
    client,
    sql,
    model_input,  # noqa: F811
    monkeypatch,
) -> None:
    planner = plans(monkeypatch, ["lunch"])
    searches({"lunch": [WEAK]})

    sent = events(chat_with_ana(client, sql)[0])
    assert [e["type"] for e in sent] == ["status", "metadata", "token", "done"]
    assert sent[1]["answered"] is False
    assert model_input == []  # the fixed reply, no answer call
    assert [m.content for m in planner.sent[1] if m.type == "tool"] == ["Nothing relevant found."]


def test_without_a_plan_it_searches_the_question_like_before(
    client,
    sql,
    model_input,  # noqa: F811
    monkeypatch,
) -> None:
    plans(monkeypatch)  # replies without searching
    asked = searches({QUESTION: [CLAY]})

    sent = events(chat_with_ana(client, sql)[0])
    assert [q for q, _, _ in asked] == [QUESTION]
    assert [e["type"] for e in sent][:1] == ["metadata"]  # no status: the agent chose nothing
    assert "[1] Source: clay.md" in model_input[0]["context"]


@pytest.mark.parametrize("failure", [RuntimeError("model is down"), TimeoutError()])
def test_a_planner_that_fails_falls_back_to_the_question(
    client, reply, sql, monkeypatch, failure
) -> None:
    plans(monkeypatch).fails = failure
    asked = searches({QUESTION: [CLAY]})

    sent = events(chat_with_ana(client, sql)[0])
    assert [q for q, _, _ in asked] == [QUESTION]
    assert sent[-1] == {"type": "done"}


def test_the_planner_knows_the_persona_and_reads_the_chat(client, reply, sql, monkeypatch):
    planner = plans(monkeypatch)
    searches({})
    bob = login(client, sql, "bob@example.com")
    persona = add_persona(sql, "Ana")
    sql("UPDATE persona_revisions SET profile = '# Ana\n\nLeads the Stonegate job.'")
    earlier = [
        {"role": "user", "content": "Which job had the soft clay?"},
        {"role": "assistant", "content": "Stonegate."},
    ]
    ask(client, bob, "How deep did its piles go?", persona_id=persona, history=earlier)

    system, *chat = planner.sent[0]
    assert "Persona: Ana" in system.content and "Leads the Stonegate job." in system.content
    assert [(m.type, m.content) for m in chat] == [
        ("human", "Which job had the soft clay?"),
        ("ai", "Stonegate."),
        ("human", "How deep did its piles go?"),
    ]


def test_status_events_arent_saved_with_the_reply(client, reply, sql, monkeypatch) -> None:
    plans(monkeypatch, ["soft clay"])
    searches({"soft clay": [CLAY]})
    bob = login(client, sql, "bob@example.com")
    chat = uuid.uuid4()
    ask(client, bob, QUESTION, chat, persona_id=add_persona(sql, "Ana"))

    saved = client.get(f"/api/chats/{chat}", headers=bob).json()["messages"][1]
    assert (saved["content"], saved["status"]) == ("Because clay.", "complete")
    # its sources are saved too (the chat page hides them here: clay.md isn't a real document)
    sources = sql("SELECT sources FROM chat_messages WHERE role = 'assistant'").scalar_one()
    assert [s["filename"] for s in sources] == ["clay.md"]


def test_turned_off_it_searches_the_question_once(client, reply, sql, monkeypatch) -> None:
    use_settings(agent_enabled=False)
    planner = plans(monkeypatch, ["soft clay"])
    asked = searches({QUESTION: [CLAY]})

    sent = events(chat_with_ana(client, sql)[0])
    assert ([q for q, _, _ in asked], planner.sent) == ([QUESTION], [])
    assert sent[0]["type"] == "metadata"


def without_status(response) -> list[dict]:
    return [e for e in events(response) if e["type"] != "status"]


# a failed search, with the agent on or off: persona chats handle errors one way either way
@pytest.mark.parametrize("agent", [True, False])
@pytest.mark.parametrize(
    "failure", [SearchError(SEARCH_DOWN), RuntimeError("connection to server was lost")]
)
def test_a_failed_search_with_nothing_found_ends_in_an_error(
    client, reply, sql, monkeypatch, agent, failure
) -> None:
    use_settings(agent_enabled=agent)
    plans(monkeypatch, ["soft clay"])

    async def failing_search(user, question, employee_id, persona_id=None):
        raise failure

    app.dependency_overrides[get_search] = lambda: failing_search
    bob = login(client, sql, "bob@example.com")
    chat = uuid.uuid4()
    response = ask(client, bob, QUESTION, chat, persona_id=add_persona(sql, "Ana"))

    # an unexpected error's own text isn't shown, and the turn is an error, not cancelled
    assert without_status(response) == [{"type": "error", "message": SEARCH_DOWN}]
    saved = client.get(f"/api/chats/{chat}", headers=bob).json()["messages"][1]
    assert saved["status"] == "error"


def test_a_failed_search_still_answers_from_what_was_found(client, reply, sql, monkeypatch):
    plans(monkeypatch, ["soft clay"], ["piles"])

    async def fails_second(user, question, employee_id, persona_id=None):
        if question == "piles":
            raise SearchError("Document search is unavailable, try again later")
        return [CLAY]

    app.dependency_overrides[get_search] = lambda: fails_second
    sent = events(chat_with_ana(client, sql)[0])
    assert [s["filename"] for s in sent[2]["sources"]] == ["clay.md"]
    assert sent[-1] == {"type": "done"}


@pytest.mark.parametrize("agent", [True, False])
def test_a_missing_api_key_ends_the_stream_with_an_error(
    client, reply, sql, monkeypatch, agent
) -> None:
    use_settings(agent_enabled=agent)
    plans(monkeypatch, ["soft clay"])
    searches({"soft clay": [CLAY], QUESTION: [CLAY]})

    async def not_set_up(body, settings):
        raise HTTPException(503, llm.NOT_SET_UP)

    monkeypatch.setattr(cloud_chat, "chat", not_set_up)
    bob = login(client, sql, "bob@example.com")
    chat = uuid.uuid4()
    response = ask(client, bob, QUESTION, chat, persona_id=add_persona(sql, "Ana"))

    assert events(response)[-1] == {"type": "error", "message": llm.NOT_SET_UP}
    assert client.get(f"/api/chats/{chat}", headers=bob).json()["messages"][1]["status"] == "error"


@pytest.mark.parametrize("persona", [None, "draft"])
def test_only_persona_chats_plan(client, reply, sql, monkeypatch, persona) -> None:
    planner = plans(monkeypatch, ["soft clay"])
    searches({})
    bob = login(client, sql, "bob@example.com")
    extra = {"persona_id": add_persona(sql, "Ana", published=False)} if persona else {}
    ask(client, bob, QUESTION, **extra)
    # a chat over all documents doesn't plan, and a draft persona is refused before it could
    assert planner.sent == []


def test_the_planner_is_quick_and_uses_the_faster_model_when_set() -> None:
    settings = Settings(
        _env_file=None,
        azure_openai_base_url="https://example.test/openai/v1/",  # never called here
        azure_openai_api_key="not-a-key",
        assessment_model="fast-model",
    )
    model = REAL_PLANNER(settings).bound
    assert (model.model_name, model.max_retries, model.request_timeout) == (
        "fast-model",
        0,
        persona_agent.PLAN_SECONDS,
    )
    # and the searches a question may cost are capped
    with pytest.raises(ValidationError):
        Settings(_env_file=None, agent_max_searches=6)


@pytest.mark.live
def test_live_planner_searches_each_part_of_a_question(client, reply, sql, monkeypatch):
    """The real planner, with a fake search and a fake answer: a two-part question should get
    a search for each part. Prints the searches to read.
    Run with: uv run pytest -m live -s tests/test_persona_agent.py"""
    if llm.azure_key(Settings()) is None:
        pytest.skip("needs AZURE_OPENAI_BASE_URL and AZURE_OPENAI_API_KEY in backend/.env")
    monkeypatch.setattr(persona_agent, "planner", REAL_PLANNER)
    asked = []

    async def by_topic(user, question, employee_id, persona_id=None):
        asked.append(question)
        words = question.lower()
        return [s for s, topic in ((CLAY, "clay"), (PILES, "pile")) if topic in words]

    app.dependency_overrides[get_search] = lambda: by_topic
    sent = events(chat_with_ana(client, sql)[0])
    print("\n" + "\n".join(asked))
    # its own searches: the question itself (the fallback) would find both at once
    assert QUESTION not in asked and len(asked) >= 2
    found = next(e for e in sent if e["type"] == "metadata")["sources"]
    assert {s["filename"] for s in found} == {"clay.md", "piles.md"}
