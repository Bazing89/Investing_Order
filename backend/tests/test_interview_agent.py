"""The interview agent through /api/interviews: the real graph, checkpointer and database,
with a scripted model. Every request builds a new graph, so each test also checks that the
agent's state is loaded back from Postgres."""

import pytest
from langchain_core.runnables import RunnableLambda

from app.core.config import Settings, get_settings
from app.main import app
from app.services import llm
from app.services.interview_agent import Assessment, Opening, Summary, TopicSummary
from app.services.InterviewStorage.topics import opening
from tests.test_documents import login
from tests.test_interviews import start, turn

TOPICS = ["Go/no-go decisions", "Teaming"]
THIN = Assessment(covered=False, gaps=["no example"], follow_up="Which pursuit was that?")
COVERED = Assessment(covered=True, gaps=[], follow_up="")
OPENING = Opening(question="Who did you team with on Stonegate?")
SUMMARY = Summary(topics=[TopicSummary(topic="Teaming", captured=["Pick a partner"], gaps=[])])
# the agent's saved state for one interview
STATE = "SELECT count(*) FROM checkpoints WHERE thread_id = :i"


class Scripted:
    """Stands in for the chat model: returns the scripted replies in order and keeps the
    messages it was sent."""

    def __init__(self) -> None:
        self.replies: list = []
        self.sent: list[str] = []

    def with_structured_output(self, schema):
        async def reply(messages):
            self.sent.append(str(messages))
            answer = self.replies.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        return RunnableLambda(reply)


@pytest.fixture
def model(client, monkeypatch) -> Scripted:
    scripted = Scripted()
    monkeypatch.setattr(llm, "chat_model", lambda settings: scripted)
    limits()
    return scripted


def limits(questions: int = 20, minutes: int = 20) -> None:
    """Pins the limits, so a developer's own .env can't change the results."""
    settings = Settings(
        _env_file=None,
        interview_max_questions=questions,
        interview_max_minutes=minutes,
        chat_idle_minutes=5,
    )
    app.dependency_overrides[get_settings] = lambda: settings


def answer(client, headers, interview_id, text, turn=None):
    """Answers the interview's current question, or the question asked after `turn` turns."""
    path = f"/api/interviews/{interview_id}"
    if turn is None:
        turn = len(client.get(path, headers=headers).json()["turns"])
    return client.post(f"{path}/answer", headers=headers, json={"turn": turn, "answer": text})


def test_the_agent_follows_up_until_a_topic_is_covered(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    interview = start(client, jane, topics=TOPICS).json()
    assert interview["answer_mode"] == "unstarted"
    assert interview["next_question"] == opening("Go/no-go decisions")

    model.replies = [THIN, COVERED, OPENING]
    first = answer(client, jane, interview["interview_id"], "We walk away from some bids.").json()
    assert first["answer_mode"] == "agent"
    assert (first["next_question"], first["current_topic"]) == ("Which pursuit was that?", 0)

    second = answer(client, jane, interview["interview_id"], "Stonegate, in 2021.").json()
    assert (second["next_question"], second["current_topic"]) == (OPENING.question, 1)
    turns = [(t["question"], t["topic"]) for t in second["turns"]]
    assert turns == [(opening("Go/no-go decisions"), 0), ("Which pursuit was that?", 0)]
    # the follow-up decision saw the earlier answer on the topic too
    assert "We walk away from some bids." in model.sent[1]


def test_the_model_sees_answers_from_earlier_topics(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane, topics=TOPICS).json()["interview_id"]

    model.replies = [COVERED, OPENING, THIN]
    answer(client, jane, interview_id, "We walked away from Stonegate in 2021.")
    answer(client, jane, interview_id, "We teamed with Halvorsen.")

    # the next topic's first question is written from what was said so far
    assert "Teaming" in model.sent[1] and "Stonegate" in model.sent[1]
    # and judging Teaming still sees the answer given under Go/no-go
    assert "[Go/no-go decisions]" in model.sent[2] and "Stonegate" in model.sent[2]


def test_covering_every_topic_completes_with_a_summary(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane, topics=["Teaming"]).json()["interview_id"]

    model.replies = [COVERED, SUMMARY]
    done = answer(client, jane, interview_id, "Pick a partner the client trusts.").json()
    assert (done["status"], done["next_question"]) == ("completed", None)
    assert done["summary"] == [{"topic": "Teaming", "captured": ["Pick a partner"], "gaps": []}]
    assert answer(client, jane, interview_id, "More.", turn=1).status_code == 409


def test_a_double_submit_saves_the_answer_once(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane, topics=TOPICS).json()["interview_id"]
    # the agent asks the same question again, so the wording alone can't tell them apart
    first = opening("Go/no-go decisions")
    model.replies = [THIN.model_copy(update={"follow_up": first})]

    assert answer(client, jane, interview_id, "Sometimes.", turn=0).status_code == 200
    # the same request again: its turn is already saved, so it's refused
    assert answer(client, jane, interview_id, "Sometimes.", turn=0).status_code == 409
    assert sql("SELECT count(*) FROM interview_turns").scalar_one() == 1


def test_an_interview_is_answered_through_one_route(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    agent = start(client, jane, topics=TOPICS).json()["interview_id"]
    model.replies = [THIN]
    answer(client, jane, agent, "Sometimes.")
    assert turn(client, jane, agent, "Q?", "A.").status_code == 409

    bob = login(client, sql, "bob@example.com")
    manual = start(client, bob, topics=TOPICS).json()["interview_id"]
    saved = turn(client, bob, manual, "Q?", "A.")
    assert saved.status_code == 200
    assert saved.json()["answer_mode"] == "manual"
    assert answer(client, bob, manual, "A.").status_code == 409


def test_the_question_limit_moves_on_and_ends_the_interview(client, sql, model) -> None:
    limits(questions=2)
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane, topics=TOPICS).json()["interview_id"]

    # one question per topic: a thin answer still moves on
    model.replies = [THIN, OPENING, SUMMARY]
    assert answer(client, jane, interview_id, "Sometimes.").json()["current_topic"] == 1
    done = answer(client, jane, interview_id, "Rarely.").json()
    assert done["status"] == "completed"
    assert len(model.sent) == 3  # the last answer went straight to the summary


def test_the_time_limit_counts_time_answering(client, sql, model) -> None:
    limits(minutes=6)
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane, topics=TOPICS).json()["interview_id"]
    ago = "UPDATE interviews SET updated_at = now() - interval '{}'"

    # a day away counts as a 5 minute break, so a resumed interview carries on
    sql(ago.format("1 day"))
    model.replies = [THIN]
    assert answer(client, jane, interview_id, "Sometimes.").json()["status"] == "in_progress"
    loaded = client.get(f"/api/interviews/{interview_id}", headers=jane).json()
    assert loaded["clock_ms"] == 300000

    # 5 + 2 minutes is over the limit
    sql(ago.format("2 minutes"))
    model.replies = [SUMMARY]
    assert answer(client, jane, interview_id, "Rarely.").json()["status"] == "completed"
    loaded = client.get(f"/api/interviews/{interview_id}", headers=jane).json()
    assert 420000 <= loaded["clock_ms"] < 430000
    assert len(model.sent) == 2


def test_finishing_early_summarizes_every_topic(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane, topics=TOPICS).json()["interview_id"]
    model.replies = [THIN, SUMMARY]
    answer(client, jane, interview_id, "We walk away from some bids.")

    done = client.post(f"/api/interviews/{interview_id}/complete", headers=jane).json()
    assert done["status"] == "completed"
    # topics never reached are in the summary prompt as well, along with the noted gaps
    assert "Teaming" in model.sent[-1] and "no example" in model.sent[-1]
    # the model only summarized Teaming: Go/no-go is still there, with the gaps noted for it
    assert done["summary"] == [
        {"topic": "Go/no-go decisions", "captured": [], "gaps": ["no example"]},
        {"topic": "Teaming", "captured": ["Pick a partner"], "gaps": []},
    ]


def test_a_failed_model_call_saves_nothing(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane, topics=TOPICS).json()["interview_id"]

    model.replies = [RuntimeError("model is down")]
    assert answer(client, jane, interview_id, "Sometimes.").status_code == 502
    assert sql("SELECT count(*) FROM interview_turns").scalar_one() == 0
    assert sql(STATE, i=interview_id).scalar_one() == 0

    # sending the same answer again works, and it is saved once
    model.replies = [THIN]
    assert len(answer(client, jane, interview_id, "Sometimes.").json()["turns"]) == 1


def test_deleting_an_interview_deletes_the_agents_state(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    interview_id = start(client, jane, topics=TOPICS).json()["interview_id"]
    model.replies = [THIN]
    answer(client, jane, interview_id, "Sometimes.")
    assert sql(STATE, i=interview_id).scalar_one() > 0

    assert client.delete(f"/api/interviews/{interview_id}", headers=jane).status_code == 204
    assert sql(STATE, i=interview_id).scalar_one() == 0


THIN_ANSWER = "Sometimes we decide not to bid."
DETAILED_ANSWER = (
    "On the 2021 Stonegate Bridge pursuit I ran our go/no-go review. The client wanted a fixed "
    "fee, the geotechnical scope was undefined, our only contact there had left, and a "
    "competitor had helped write the RFP. We score every pursuit on four gates: relationship, "
    "scope clarity, competitive position and margin. It failed relationship and scope, so we "
    "declined. The firm that won it overran that scope by about 30 percent. The lesson I pass "
    "on: if we didn't help shape the RFP and the scope is vague, walk away early and spend "
    "that effort on a client we already know."
)


@pytest.mark.live
def test_live_follow_ups_depend_on_the_answer(client, sql) -> None:
    """The real model, the same question, two answers: a thin one gets a follow-up on the
    topic, a detailed one moves on to the next topic. Run with: uv run pytest -m live -s"""
    settings = Settings(interview_max_questions=20, interview_max_minutes=20)
    if llm.azure_key(settings) is None:
        pytest.skip("needs AZURE_OPENAI_BASE_URL and AZURE_OPENAI_API_KEY in backend/.env")
    app.dependency_overrides[get_settings] = lambda: settings

    replies = {}
    for name, text in (("thin", THIN_ANSWER), ("detailed", DETAILED_ANSWER)):
        user = login(client, sql, f"{name}@example.com")
        interview_id = start(client, user, topics=TOPICS).json()["interview_id"]
        replies[name] = answer(client, user, interview_id, text).json()
        print(f"\n{name} answer, next question: {replies[name]['next_question']}")

    assert replies["thin"]["current_topic"] == 0
    assert replies["detailed"]["current_topic"] == 1
