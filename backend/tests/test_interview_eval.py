"""S4-21: the timed interview-to-draft flow, end to end through the API.

Six synthetic interviews (three people from sample-data/synthetic, each once with detailed
answers and once with sparse ones) go through /api/interviews: start, answer every question the
agent asks, confirm the transcript, then build a persona draft from it. Each answer is recorded
as taking a set number of minutes (its question's time is moved back), so the agent's real
20 minute limit applies without waiting.

Sparse interviews plant gaps: on two topics every answer says nothing. A case flags gaps
correctly when the agent's final summary lists gaps on every planted topic, and (detailed ones)
when no topic that was answered is reported as not covered at all.

The offline run (with the suite) uses a stand-in model that judges answers by their length, and
checks the mechanics: the clock, the limits, retries, and confirm to draft. The live run uses
the real Azure model and writes tests/evaluations/s4-21-results.json, for
tests/evaluations/S4-21.md:
    uv run pytest -m live -s tests/test_interview_eval.py
"""

import json
import re
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pytest
from langchain_core.runnables import RunnableLambda

from app.core.config import Settings, get_settings
from app.main import app
from app.services import llm
from app.services.interview_agent import Assessment, Opening, Summary, TopicSummary
from app.services.InterviewStorage.topics import ROLE_TOPICS
from app.services.persona_draft import Draft, Point, TopicPoints
from tests.test_documents import login
from tests.test_interview_agent import answer
from tests.test_interviews import start

SYNTHETIC = Path(__file__).resolve().parents[2] / "sample-data" / "synthetic"
RESULTS = Path(__file__).parent / "evaluations" / "s4-21-results.json"
BD, OPS = "Business Development & Strategy", "Regional Operations Director"
MINUTES = {"detailed": 2.0, "sparse": 1.0}  # how long each answer is recorded as taking
TARGET_MINUTES = (10, 20)
DRAFT_TARGET_SECONDS = 24 * 60 * 60
# answers that say nothing, for the planted gaps
NOTHING = (
    "I don't really get involved in that.",
    "Not much to say there, honestly.",
    "Someone else usually handles that side.",
    "I'd have to think about it.",
)
# the words that pick a person's answers for each topic, from the questions they answered
KEYWORDS = {
    "Deciding go/no-go on a pursuit": ("go/no-go", "no-go", "walk away", "pursue", "gates"),
    "Capture planning and pursuit strategy": ("capture", "pursuit", "strategy", "budget"),
    "Client and executive relationships": ("relationship", "client", "trust", "executive"),
    "Teaming and partner selection": ("teaming", "partner", "prime", "sub "),
    "Debriefs and lessons from wins and losses": ("debrief", "loss", "lost", "lesson", "win"),
    "Staffing across offices": ("staffing", "bench", "hire", "capacity"),
    "Measuring and improving utilization": ("utilization", "billable", "realization"),
    "Office operations and performance": ("office", "scorecard", "performance", "backlog"),
    "Leadership development and succession": ("leader", "succession", "mentor", "promot"),
    "Retention and culture": ("retention", "turnover", "culture", "stay interview"),
}
PLANTED = {
    BD: ("Teaming and partner selection", "Debriefs and lessons from wins and losses"),
    OPS: ("Measuring and improving utilization", "Retention and culture"),
}
PEOPLE = (
    ("Bob_Reynolds", "Bob Reynolds", BD),
    ("John_Smith", "John Smith", BD),
    ("Karen_Walsh", "Karen Walsh", OPS),
)


@dataclass(frozen=True)
class Case:
    folder: str
    name: str
    role: str
    detail: str  # "detailed" or "sparse"

    @property
    def planted(self) -> tuple[str, ...]:
        return PLANTED[self.role] if self.detail == "sparse" else ()

    @property
    def email(self) -> str:
        return f"{self.folder.lower()}-{self.detail}@example.com"


CASES = [Case(f, n, r, d) for f, n, r in PEOPLE for d in ("detailed", "sparse")]


@dataclass
class Result:
    case: str
    detail: str
    minutes: float
    questions: int
    reached: list[str]
    planted: list[str]
    flagged: list[str]  # topics the summary lists gaps on
    not_covered: list[str]  # topics the summary says nothing was captured on
    gaps_correct: bool
    within_target_minutes: bool
    retries: dict = field(default_factory=dict)
    transcript_status: str = ""
    confirm_to_draft_seconds: float = 0.0
    draft_usable: bool = False
    credited_topics: list[str] = field(default_factory=list)
    summary: list = field(default_factory=list)


def qa_pairs(folder: str) -> list[tuple[str, str]]:
    """Every (question, answer) in a person's 04_Interview_QA files, answers on one line."""
    pairs = []
    for path in sorted((SYNTHETIC / folder / "04_Interview_QA").glob("*.md")):
        for block in re.split(r"^### ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
            question, _, body = block.partition("\n")
            body = re.split(r"^\*Tags:\*|^---", body, flags=re.M)[0]
            reply = re.sub(r"^\*\*[^*]+:\*\*\s*", "", body.strip())
            pairs.append((re.sub(r"^Q\d+\.\s*", "", question).strip(), " ".join(reply.split())))
    return pairs


def answers_for(pairs: list[tuple[str, str]], topic: str) -> list[str]:
    """The person's answers to the questions most about this topic, best first."""
    words = KEYWORDS[topic]
    scored = [(sum(question.lower().count(w) for w in words), reply) for question, reply in pairs]
    return [reply for score, reply in sorted(scored, key=lambda s: -s[0]) if score > 0]


def first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s", text, maxsplit=1)[0]


def reply(case: Case, topic: str, pools: dict[str, list[str]], count: Counter) -> str:
    """What the interviewee says next on this topic."""
    count[topic] += 1
    if topic in case.planted:
        return NOTHING[(count[topic] - 1) % len(NOTHING)]
    pool = pools[topic]
    if not pool:
        return "That's everything I have on that."
    text = pool.pop(0)
    return text if case.detail == "detailed" else first_sentence(text)


def send(retries: Counter, key: str, request, *args, attempts: int = 3, **kwargs):
    """Sends a request, again after a 502 (a failed model call saves nothing)."""
    for _ in range(attempts):
        response = request(*args, **kwargs)
        if response.status_code != 502:
            return response
        retries[key] += 1
    return response


BACK = (
    "UPDATE interviews SET updated_at = now() - make_interval(secs => :s) WHERE interview_id = :i"
)


def run(client, sql, case: Case) -> Result:
    """One interview, from start to a generated draft."""
    # A normal non-admin account: confirmation creates its single personal persona.
    headers = login(client, sql, case.email, role="executive")
    topics = ROLE_TOPICS[case.role]
    interview = start(
        client,
        headers,
        subject=f"{case.name}: knowledge transfer",
        target_persona=case.name,
        role=case.role,
        topics=topics,
    ).json()
    iid = interview["interview_id"]
    pairs = qa_pairs(case.folder)
    pools = {t: answers_for(pairs, t) for t in topics}
    count, retries = Counter(), Counter()

    while interview["status"] != "completed":
        text = reply(case, topics[interview["current_topic"]], pools, count)
        # the time spent answering: the question was asked this many minutes ago
        sql(BACK, s=MINUTES[case.detail] * 60, i=iid)
        turn = len(interview["turns"])
        response = send(retries, "answer", answer, client, headers, iid, text, turn)
        assert response.status_code == 200, response.text
        interview = response.json()

    summary = interview["summary"]
    reached = list(dict.fromkeys(topics[t["topic"]] for t in interview["turns"]))
    flagged = [s["topic"] for s in summary if s["gaps"]]
    not_covered = [s["topic"] for s in summary if not s["captured"]]
    answered = [t for t in reached if t not in case.planted]
    if case.detail == "sparse":
        correct = all(t in flagged for t in case.planted)
    else:
        correct = not any(t in not_covered for t in answered)
    minutes = interview["clock_ms"] / 60000

    # confirm the transcript as it is, then build the person's persona draft from it
    began = time.monotonic()
    body = {"answers": [{"id": t["id"], "answer": t["answer"]} for t in interview["turns"]]}
    confirmed = client.post(f"/api/interviews/{iid}/confirm", headers=headers, json=body)
    assert confirmed.status_code == 200, confirmed.text
    document = confirmed.json()["document_id"]
    status = client.get(f"/api/documents/{document}", headers=headers).json()["status"]
    persona = client.get(f"/api/interviews/{iid}", headers=headers).json()["persona_id"]
    assert persona is not None
    path = f"/api/personas/{persona}/draft/generate"
    generated = send(retries, "draft", client.post, path, headers=headers)
    elapsed = time.monotonic() - began
    profile = generated.json().get("profile", "") if generated.status_code == 200 else ""
    credited = [t for t in topics if f"### {t}" in profile]
    usable = (
        generated.status_code == 200
        and bool(credited)
        and f'Interview "{case.name}: knowledge transfer"' in profile
        and not re.search(r"\b[ADS]\d+\b", profile.split("## Gaps")[0])
    )
    return Result(
        case=case.name,
        detail=case.detail,
        minutes=round(minutes, 1),
        questions=len(interview["turns"]),
        reached=reached,
        planted=list(case.planted),
        flagged=flagged,
        not_covered=not_covered,
        gaps_correct=correct,
        # to the tenth of a minute: the real clock adds the milliseconds each request takes
        within_target_minutes=TARGET_MINUTES[0] <= round(minutes, 1) <= TARGET_MINUTES[1],
        retries=dict(retries),
        transcript_status=status,
        confirm_to_draft_seconds=round(elapsed, 1),
        draft_usable=usable,
        credited_topics=credited,
        summary=summary,
    )


def table(results: list[Result]) -> str:
    rows = [
        "| Case | Answers | Minutes | Questions | Planted flagged | Gaps correct | Draft usable"
        " | Confirm to draft (s) | Retries |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        planted = f"{sum(t in r.flagged for t in r.planted)}/{len(r.planted)}" if r.planted else "-"
        retried = ", ".join(f"{k} {v}" for k, v in r.retries.items()) or "none"
        rows.append(
            f"| {r.case} | {r.detail} | {r.minutes} | {r.questions} | {planted}"
            f" | {'yes' if r.gaps_correct else 'no'} | {'yes' if r.draft_usable else 'no'}"
            f" | {r.confirm_to_draft_seconds} | {retried} |"
        )
    correct = sum(r.gaps_correct for r in results)
    rows.append("")
    rows.append(f"Gaps flagged correctly: {correct} of {len(results)} cases")
    return "\n".join(rows)


def evaluation(client, sql, settings: Settings) -> list[Result]:
    app.dependency_overrides[get_settings] = lambda: settings
    return [run(client, sql, case) for case in CASES]


# offline: a stand-in model, so the mechanics are checked with every test run


class ByLength:
    """Stands in for the model: a long answer covers its topic, a short one doesn't. fail
    makes the next calls for a schema fail first, to exercise the retries."""

    def __init__(self) -> None:
        self.fail: Counter[str] = Counter()

    def with_structured_output(self, schema):
        async def reply(messages):
            if self.fail[schema.__name__]:
                self.fail[schema.__name__] -= 1
                raise RuntimeError("model is down")
            system, human = messages[0][1], messages[-1][1]
            return {
                Assessment: assess,
                Opening: lambda s, h: Opening(question="Can you walk me through an example?"),
                Summary: summarize,
                Draft: write,
            }[schema](system, human)

        return RunnableLambda(reply)


def assess(system: str, human: str) -> Assessment:
    covered = len(human.rsplit("\nA: ", 1)[-1]) > 300
    gaps = [] if covered else ["No concrete example yet"]
    follow_up = "" if covered else "Can you give me a concrete example?"
    return Assessment(covered=covered, gaps=gaps, follow_up=follow_up)


def summarize(system: str, human: str) -> Summary:
    topics = re.findall(r"^- (.+)$", system.split("Gaps the interviewer")[0], flags=re.M)
    turns = re.findall(r"\[(.+?)\]\nQ: .*?\nA: (.*?)(?=\n\n\[|\Z)", human, flags=re.S)
    summary = []
    for topic in topics:
        captured = [a[:80] for t, a in turns if t == topic and len(a) > 300]
        gaps = [] if captured else ["Nothing concrete captured"]
        summary.append(TopicSummary(topic=topic, captured=captured, gaps=gaps))
    return Summary(topics=summary)


def write(system: str, human: str) -> Draft:
    answers = re.findall(
        r"\[(.+?)\] Interviewer \(context only\): .*?\nA(\d+): (.*?)(?=\n\n|\Z)", human, flags=re.S
    )
    by_topic: dict[str, list[Point]] = {}
    for topic, number, text in answers:
        if text not in NOTHING and len(text) > 40:  # anything that says something
            point = Point(text=first_sentence(text)[:160], evidence=[f"A{number}"])
            by_topic.setdefault(topic, []).append(point)
    topics = [TopicPoints(topic=t, points=p) for t, p in by_topic.items()]
    return Draft(
        overview="Knowledge captured in the interview.",
        topics=topics,
        decisions=[],
        style=[],
        gaps=[],
    )


def test_the_interview_to_draft_flow(client, sql, tmp_path, monkeypatch) -> None:
    model = ByLength()
    monkeypatch.setattr(llm, "chat_model", lambda settings: model)
    # one failed call while interviewing and one while drafting: both are sent again
    model.fail.update({"Assessment": 1, "Draft": 1})
    settings = Settings(
        _env_file=None,
        storage_root=str(tmp_path),
        interview_max_questions=20,
        interview_max_minutes=20,
        chat_idle_minutes=5,
    )

    results = evaluation(client, sql, settings)
    print("\n" + table(results))
    for r in results:
        assert r.within_target_minutes, (r.case, r.detail, r.minutes)
        assert r.gaps_correct, (r.case, r.detail, r.flagged)
        assert r.draft_usable and r.transcript_status == "ready", (r.case, r.detail)
        assert r.confirm_to_draft_seconds < DRAFT_TARGET_SECONDS
    # sparse answers get followed up until a limit ends the interview
    sparse = [r for r in results if r.detail == "sparse"]
    assert all(r.questions == 20 or r.minutes >= 20 for r in sparse)
    # the two failed calls were each retried once, in the first interview
    assert results[0].retries == {"answer": 1, "draft": 1}


@pytest.mark.live
def test_live_interview_to_draft_flow(client, sql, tmp_path) -> None:
    """The real model. Writes the results for tests/evaluations/S4-21.md."""
    settings = Settings(
        storage_root=str(tmp_path),
        interview_max_questions=20,
        interview_max_minutes=20,
        chat_idle_minutes=5,
    )
    if llm.azure_key(settings) is None:
        pytest.skip("needs AZURE_OPENAI_BASE_URL and AZURE_OPENAI_API_KEY in backend/.env")

    began = time.monotonic()
    results = evaluation(client, sql, settings)
    print("\n" + table(results))
    RESULTS.parent.mkdir(exist_ok=True)
    report = {
        "ran_at": time.strftime("%Y-%m-%d %H:%M"),
        "run_seconds": round(time.monotonic() - began),
        "model": settings.chat_model,
        "cases": [asdict(r) for r in results],
    }
    RESULTS.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nwritten to {RESULTS}")
