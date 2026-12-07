"""Building a persona's draft from its approved knowledge (S4-13): the contributors' confirmed
interviews and the persona's indexed sources, through POST /api/personas/{id}/draft/generate,
with a scripted model."""

import json
import re

import pytest
from langchain_core.runnables import RunnableLambda

from app.core.config import Settings, get_settings
from app.main import app
from app.services import llm
from app.services.persona_draft import Draft, Point, TopicPoints
from tests.test_chats import user_id
from tests.test_documents import login
from tests.test_persona_lifecycle import linked_profile, review, revisions, step
from tests.test_personas import add_doc, add_persona

GO = "Go/no-go decisions"
QUESTION = "Our records say you designed the Kestrel Bridge foundations. What did you learn?"
ANSWER = "I'd rather talk about Stonegate: we declined it because the scope was vague."


class Scripted:
    """Stands in for the chat model: returns `reply` and keeps the messages it was sent."""

    def __init__(self) -> None:
        self.reply: Draft | Exception = draft()
        self.sent: list[str] = []
        self.meanwhile = lambda: None  # runs while it "writes", to look at the database

    def with_structured_output(self, schema):
        async def answer(messages):
            self.sent.append(str(messages))
            self.meanwhile()
            if isinstance(self.reply, Exception):
                raise self.reply
            return self.reply

        return RunnableLambda(answer)


@pytest.fixture
def model(client, monkeypatch) -> Scripted:
    scripted = Scripted()
    monkeypatch.setattr(llm, "chat_model", lambda settings: scripted)
    limit()
    return scripted


def limit(chars: int = 100_000) -> None:
    """Pins the size budget, so a developer's own .env can't change the results."""
    settings = Settings(_env_file=None, max_context_chars=chars)
    app.dependency_overrides[get_settings] = lambda: settings


def draft(**changes) -> Draft:
    point = Point(text="Walk away when the scope is vague.", evidence=["A1"])
    values = {
        "overview": "A geotechnical lead who decides which bids to chase.",
        "topics": [TopicPoints(topic=GO, points=[point])],
        "decisions": [Point(text="Declined Stonegate over a vague scope.", evidence=["A1"])],
        "style": [],
        "gaps": ["No teaming example"],
    }
    return Draft(**(values | changes))


def interview(sql, employee: int, email: str, turns, topics=(GO,), summary=None) -> None:
    """A confirmed interview of this employee. turns are (question, answer, topic index)."""
    interview_id = sql(
        "INSERT INTO interviews (user_id, employee_id, subject, topics, status, ended_at,"
        " confirmed_at, summary)"
        " VALUES (:u, :e, 'Stonegate', :t, 'completed', now(), now(), CAST(:s AS jsonb))"
        " RETURNING interview_id",
        u=user_id(sql, email),
        e=employee,
        t=list(topics),
        s=json.dumps(summary),
    ).scalar_one()
    for question, answer, topic in turns:
        sql(
            "INSERT INTO interview_turns (interview_id, question, answer, topic)"
            " VALUES (:i, :q, :a, :t)",
            i=interview_id,
            q=question,
            a=answer,
            t=topic,
        )


def section(sql, document: int, text: str, heading: str = "Notes") -> None:
    sql(
        "INSERT INTO sections (document_id, ordinal, heading, content) VALUES (:d, 0, :h, :c)",
        d=document,
        h=heading,
        c=text,
    )


def bobs_persona(client, sql) -> tuple[dict, int, int]:
    """Jane owns a draft persona of Bob, who has a confirmed interview. Returns (jane, bob's
    profile, persona)."""
    jane = login(client, sql, "jane@example.com")
    login(client, sql, "bob@example.com")
    bob = linked_profile(sql, "bob@example.com", "Bob Reynolds")
    interview(sql, bob, "bob@example.com", [(QUESTION, ANSWER, 0)])
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(sql, "Bob", owner, published=False, contributors=[bob])
    return jane, bob, persona


def generate(client, headers, persona: int, **body):
    path = f"/api/personas/{persona}/draft/generate"
    return client.post(path, headers=headers, json=body or None)


def test_an_interview_alone_builds_the_draft(client, sql, model) -> None:
    jane, _, persona = bobs_persona(client, sql)
    # ids the model writes into the text are taken out, the draft shows its sources itself
    model.reply = draft(overview="A geotechnical lead who decides which bids to chase. [A1, a2]")

    response = generate(client, jane, persona)
    assert response.status_code == 200
    profile = response.json()["profile"]
    assert revisions(client, jane, persona) == [(1, "draft", profile)]
    assert profile.startswith("# Bob\n\nA geotechnical lead who decides which bids to chase.\n")
    point = '- Walk away when the scope is vague. (interview "Stonegate")'
    assert f"### {GO}\n\n**Bob Reynolds**\n\n{point}" in profile
    assert (
        '- Declined Stonegate over a vague scope. (Bob Reynolds: interview "Stonegate")' in profile
    )
    assert "## Style\n\nNothing documented yet." in profile
    assert "- No teaming example" in profile
    assert '## Sources\n\n- Interview "Stonegate" with Bob Reynolds, confirmed' in profile


def test_the_interviewers_questions_are_never_credited(client, sql, model) -> None:
    jane, _, persona = bobs_persona(client, sql)
    # the model credits the question: it cites no answer, or an id that isn't one
    from_question = Point(text="Designed the Kestrel Bridge foundations.", evidence=[])
    made_up = Point(text="Led the Kestrel Bridge design.", evidence=["Q1"])
    model.reply = draft(topics=[TopicPoints(topic=GO, points=[from_question, made_up])])

    profile = generate(client, jane, persona).json()["profile"]
    assert "Kestrel" not in profile
    assert f"No knowledge captured on {GO} yet" in profile
    # the question reaches the model as context only, with no id to cite
    assert f"Interviewer (context only): {QUESTION}\\nA1: {ANSWER}" in model.sent[0]


def test_a_name_from_a_question_is_kept_only_when_the_answer_says_it(client, sql, model) -> None:
    jane, bob, persona = bobs_persona(client, sql)
    harbor = [("How did the Harbor Point bid go?", "We won Harbor Point by teaming early.", 0)]
    interview(sql, bob, "bob@example.com", harbor)
    echoed = Point(text="Prefers Stonegate to the Kestrel Bridge foundations.", evidence=["A1"])
    repeated = Point(text="Won Harbor Point by teaming early.", evidence=["A2"])
    model.reply = draft(decisions=[echoed, repeated])

    profile = generate(client, jane, persona).json()["profile"]
    assert "Kestrel" not in profile
    assert '- Won Harbor Point by teaming early. (Bob Reynolds: interview "Stonegate")' in profile


def test_sources_add_to_the_interview_and_are_grouped_by_topic_and_person(
    client, sql, model
) -> None:
    jane = login(client, sql, "jane@example.com")
    login(client, sql, "bob@example.com")
    login(client, sql, "karen@example.com")
    bob = linked_profile(sql, "bob@example.com", "Bob Reynolds")
    karen = linked_profile(sql, "karen@example.com", "Karen Walsh")
    interview(sql, bob, "bob@example.com", [(QUESTION, ANSWER, 0)])
    review = add_doc(sql, karen)
    section(sql, review, "Score every pursuit on four gates.")
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(
        sql, "Team", owner, published=False, contributors=[bob, karen], sources=[review]
    )
    together = Point(text="Both decline vague scopes.", evidence=["a1", "D1"])
    gates = Point(text="Scores pursuits on four gates.", evidence=["D1"])
    model.reply = draft(topics=[TopicPoints(topic=GO, points=[gates, together])])

    profile = generate(client, jane, persona).json()["profile"]
    assert (
        f"### {GO}\n\n**Bob Reynolds, Karen Walsh**\n\n"
        '- Both decline vague scopes. (interview "Stonegate"; notes.md)\n\n'
        "**Karen Walsh**\n\n- Scores pursuits on four gates. (notes.md)"
    ) in profile
    assert "- notes.md (Karen Walsh)" in profile
    assert "No confirmed interview from Karen Walsh yet" in profile
    assert "notes.md D1: (Notes) Score every pursuit on four gates." in model.sent[0]


def test_only_approved_readable_indexed_knowledge_is_used(client, sql, model) -> None:
    jane, bob, persona = bobs_persona(client, sql)
    login(client, sql, "sam@example.com")
    sam = linked_profile(sql, "sam@example.com", "Sam")
    # a private document jane can't read, one not indexed yet, and bob's interview transcript
    hidden = add_doc(sql, sam, confidentiality="private")
    waiting = add_doc(sql, bob, status="processing")
    transcript = add_doc(sql, bob)
    sql("UPDATE documents SET doc_type = 'interview' WHERE id = :d", d=transcript)
    for document in (hidden, waiting, transcript):
        section(sql, document, f"Secret text {document}")
        sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=document)
    # an interview that isn't confirmed yet, and one of someone who isn't a contributor
    sql("UPDATE interviews SET confirmed_at = NULL")
    interview(sql, bob, "bob@example.com", [("Q?", "Confirmed answer.", 0)])
    interview(sql, sam, "sam@example.com", [("Q?", "Not a contributor.", 0)])

    profile = generate(client, jane, persona).json()["profile"]
    sent = model.sent[0]
    assert "Confirmed answer." in sent and ANSWER not in sent and "Not a contributor." not in sent
    assert "Secret text" not in sent
    assert "Not indexed yet, so not used: notes.md" in profile
    assert "1 source(s) left out: not everyone who sees the persona can open them" in profile


def test_a_source_someone_behind_the_persona_cant_open_is_left_out(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    login(client, sql, "bob@example.com")
    bob = linked_profile(sql, "bob@example.com", "Bob Reynolds")
    interview(sql, bob, "bob@example.com", [(QUESTION, ANSWER, 0)])
    owner = user_id(sql, "jane@example.com")
    # jane's own private notes: she can open both, bob (who reviews the draft) only the shared
    janes = linked_profile(sql, "jane@example.com", "Jane")
    hers, shared = add_doc(sql, janes, "private"), add_doc(sql, janes, "private")
    sql("UPDATE documents SET filename = 'hers.md' WHERE id = :d", d=hers)
    sql("INSERT INTO document_access VALUES (:d, :u)", d=shared, u=user_id(sql, "bob@example.com"))
    section(sql, hers, "Jane's secret.")
    section(sql, shared, "Shared with Bob.")
    persona = add_persona(
        sql,
        "Bob",
        owner,
        published=False,
        visibility="private",
        contributors=[bob],
        sources=[hers, shared],
    )

    profile = generate(client, jane, persona).json()["profile"]
    assert "Shared with Bob." in model.sent[0] and "Jane's secret." not in model.sent[0]
    assert "hers.md" not in profile
    assert "1 source(s) left out: not everyone who sees the persona can open them" in profile


def test_gaps_the_interview_agent_noted_are_kept(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    login(client, sql, "bob@example.com")
    bob = linked_profile(sql, "bob@example.com", "Bob Reynolds")
    summary = [{"topic": GO, "captured": [], "gaps": ["no example of a declined bid"]}]
    interview(sql, bob, "bob@example.com", [(QUESTION, ANSWER, 0)], summary=summary)
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(sql, "Bob", owner, published=False, contributors=[bob])

    profile = generate(client, jane, persona).json()["profile"]
    assert f"- {GO}: no example of a declined bid (Bob Reynolds)" in profile


def test_what_doesnt_fit_the_budget_is_left_out_and_flagged(client, sql, model) -> None:
    long = "Pile capacity notes. " * 60  # about 1,300 characters
    jane, bob, persona = bobs_persona(client, sql)
    document = add_doc(sql, bob)
    section(sql, document, long)
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=document)
    limit(chars=1000)  # the smallest budget allowed: the interview fits, the document doesn't

    profile = generate(client, jane, persona).json()["profile"]
    assert "Too long to fit in one draft: notes.md (Bob Reynolds)" in profile
    assert ANSWER in model.sent[0] and "Pile capacity" not in model.sent[0]


def test_every_contributor_gets_a_share_when_the_budget_runs_out(client, sql, model) -> None:
    # Bob's documents were uploaded first and would fill the budget on their own
    jane = login(client, sql, "jane@example.com")
    login(client, sql, "bob@example.com")
    login(client, sql, "karen@example.com")
    bob = linked_profile(sql, "bob@example.com", "Bob Reynolds")
    karen = linked_profile(sql, "karen@example.com", "Karen Walsh")
    bobs = [add_doc(sql, bob) for _ in range(3)]
    for number, document in enumerate(bobs, 1):
        section(sql, document, f"Bob pursuit note {number}. " + "Aviation capture. " * 22)
    karens = add_doc(sql, karen)
    section(sql, karens, "Karen staffs offices by utilization. " + "Operations. " * 32)
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(
        sql, "Team", owner, published=False, contributors=[bob, karen], sources=[*bobs, karens]
    )
    limit(chars=1000)  # room for two of the four sections
    model.reply = draft(
        topics=[
            TopicPoints(topic=GO, points=[Point(text="Staffs by utilization.", evidence=["D2"])])
        ],
        decisions=[],
    )

    profile = generate(client, jane, persona).json()["profile"]
    sent = model.sent[0]
    # they took turns: Bob's first note, then Karen's, and Bob's later notes are what's left out
    assert "Bob pursuit note 1." in sent and "Karen staffs offices by utilization." in sent
    assert "Bob pursuit note 2." not in sent
    assert (
        "Too long to fit in one draft: notes.md (Bob Reynolds), notes.md (Bob Reynolds)" in profile
    )


def test_a_long_interview_doesnt_crowd_out_another_contributors_documents(
    client, sql, model
) -> None:
    # Karen was interviewed at length; Bob only has a document
    jane = login(client, sql, "jane@example.com")
    login(client, sql, "bob@example.com")
    login(client, sql, "karen@example.com")
    bob = linked_profile(sql, "bob@example.com", "Bob Reynolds")
    karen = linked_profile(sql, "karen@example.com", "Karen Walsh")
    answers = [(f"Question {n}?", f"Karen answer {n}. " + "Staffing. " * 40, 0) for n in (1, 2, 3)]
    interview(sql, karen, "karen@example.com", answers)
    bobs = add_doc(sql, bob)
    section(sql, bobs, "Bob scores pursuits on four gates. " + "Capture. " * 40)
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(
        sql, "Team", owner, published=False, contributors=[bob, karen], sources=[bobs]
    )
    limit(chars=1100)  # room for two of the four pieces
    model.reply = draft(decisions=[])

    generate(client, jane, persona)
    sent = model.sent[0]
    # turns: Karen's first answer, then Bob's section, and Karen's later answers are left out
    assert "Karen answer 1." in sent and "Bob scores pursuits on four gates." in sent
    assert "Karen answer 2." not in sent


def test_a_contributors_own_material_comes_before_other_peoples_sources(client, sql, model) -> None:
    # Bob is the only contributor; one of Karen's documents was also attached as a source
    jane, bob, persona = bobs_persona(client, sql)
    more = [(f"Question {n}?", f"Bob answer {n}. " + "Piles. " * 40, 0) for n in (1, 2)]
    interview(sql, bob, "bob@example.com", more)
    login(client, sql, "karen@example.com")
    karens = add_doc(sql, linked_profile(sql, "karen@example.com", "Karen Walsh"))
    section(sql, karens, "Karen staffs offices by utilization. " + "Ops. " * 60)
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=karens)
    limit(chars=1000)  # Bob's three answers fill it; taking turns by owner, Karen's would get in

    profile = generate(client, jane, persona).json()["profile"]
    # as before this change: Bob's answers first, Karen's document is what's left out
    assert "Bob answer 1." in model.sent[0] and "Bob answer 2." in model.sent[0]
    assert "Karen staffs" not in model.sent[0]
    assert "Too long to fit in one draft: notes.md (Karen Walsh)" in profile


def test_one_persons_interview_answers_come_before_their_documents(client, sql, model) -> None:
    jane, bob, persona = bobs_persona(client, sql)
    document = add_doc(sql, bob)
    section(sql, document, "Pile capacity notes. " + "Clay. " * 159)  # just fits alone
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=document)
    limit(chars=1000)  # room for the answer or the section, not both

    profile = generate(client, jane, persona).json()["profile"]
    assert ANSWER in model.sent[0] and "Pile capacity" not in model.sent[0]
    assert "Too long to fit in one draft: notes.md (Bob Reynolds)" in profile


def test_a_question_the_model_never_saw_lends_it_no_names(client, sql, model) -> None:
    # the second answer doesn't fit, so its question ("Harbor Point") never reaches the model
    jane, bob, persona = bobs_persona(client, sql)
    long = [("How did the Harbor Point bid go?", "We teamed early. " + "Detail. " * 150, 0)]
    interview(sql, bob, "bob@example.com", long)
    limit(chars=1000)
    point = Point(text="Won Harbor Point by teaming early.", evidence=["A1"])
    model.reply = draft(decisions=[point])

    profile = generate(client, jane, persona).json()["profile"]
    assert "Harbor Point" not in model.sent[0]
    assert "Won Harbor Point by teaming early." in profile  # not mistaken for a borrowed name


def test_a_source_too_long_to_fit_is_drafted_from_its_summary(client, sql, model) -> None:
    jane, bob, persona = bobs_persona(client, sql)
    document = add_doc(sql, bob)
    section(sql, document, "Pile capacity notes. " * 60)
    sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=document)
    sql(  # its RAPTOR summary (raptor.py)
        "INSERT INTO persona_summaries"
        " (persona_id, level, content, document_ids, embedding, embedding_model)"
        " VALUES (:p, 1, 'Static load tests before fixing pile lengths.', :d,"
        " array_fill(0.1, ARRAY[1536])::vector, 'm')",
        p=persona,
        d=[document],
    )
    limit(chars=1000)
    pile = Point(text="Load tests piles before fixing lengths.", evidence=["S1"])
    model.reply = draft(topics=[TopicPoints(topic="Piles", points=[pile])])

    profile = generate(client, jane, persona).json()["profile"]
    assert "S1: Static load tests before fixing pile lengths." in model.sent[0]
    assert "- Load tests piles before fixing lengths. (summary of notes.md)" in profile
    assert "- Summary of notes.md (Bob Reynolds)" in profile
    # a summary is never the whole document, so the draft says what's missing
    partly = "Only partly in this draft (the rest through summaries): notes.md (Bob Reynolds)"
    assert partly in profile and "Too long to fit" not in profile


def test_a_summary_of_another_file_with_the_same_name_is_not_used(client, sql, model) -> None:
    jane, bob, persona = bobs_persona(client, sql)
    login(client, sql, "karen@example.com")
    karen = linked_profile(sql, "karen@example.com", "Karen Walsh")
    # both are notes.md: bob's fits, karen's is too long
    bobs, karens = add_doc(sql, bob), add_doc(sql, karen)
    section(sql, bobs, "Short.")
    section(sql, karens, "Pile capacity notes. " * 60)
    for document in (bobs, karens):
        sql("INSERT INTO persona_sources VALUES (:p, :d)", p=persona, d=document)
    sql(  # a summary of bob's notes.md only
        "INSERT INTO persona_summaries"
        " (persona_id, level, content, document_ids, embedding, embedding_model)"
        " VALUES (:p, 1, 'Bob keeps short notes.', :d, array_fill(0.1, ARRAY[1536])::vector, 'm')",
        p=persona,
        d=[bobs],
    )
    limit(chars=1000)

    profile = generate(client, jane, persona).json()["profile"]
    assert "Bob keeps short notes." not in model.sent[0]
    assert "Too long to fit in one draft: notes.md (Karen Walsh)" in profile


def alexs_report_persona(client, sql, model) -> tuple[dict, dict, int, int, dict]:
    """Jane's private persona of Alex, with a draft generated from report.md: Alex's private
    document that only he and Jane can open. Bob has an account and a profile but isn't behind
    it. Returns (jane, admin, persona, alex's profile, alex)."""
    jane = login(client, sql, "jane@example.com")
    alex_login = login(client, sql, "alex@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    alex = linked_profile(sql, "alex@example.com", "Alex Chen")
    report = add_doc(sql, alex, "private")
    sql("UPDATE documents SET filename = 'report.md' WHERE id = :d", d=report)
    sql("INSERT INTO document_access VALUES (:d, :u)", d=report, u=user_id(sql, "jane@example.com"))
    section(sql, report, "Report text.")
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(
        sql,
        "Alex",
        owner,
        published=False,
        visibility="private",
        contributors=[alex],
        sources=[report],
    )
    point = Point(text="Learned from the report.", evidence=["D1"])
    model.reply = draft(topics=[TopicPoints(topic=GO, points=[point])])
    assert "report.md" in generate(client, jane, persona).json()["profile"]
    login(client, sql, "bob@example.com")
    linked_profile(sql, "bob@example.com", "Bob Reynolds")
    return jane, admin, persona, alex, alex_login


def test_adding_someone_who_cant_open_the_live_versions_sources_is_refused(
    client, sql, model
) -> None:
    jane, admin, persona, alex, alex_login = alexs_report_persona(client, sql, model)
    step(client, jane, persona, "draft/submit")
    review(client, alex_login, persona, "approve")
    assert step(client, jane, persona, "publish").status_code == 200

    bob = sql("SELECT id FROM employees WHERE full_name = 'Bob Reynolds'").scalar_one()
    team = {"kind": "team", "contributor_ids": [alex, bob]}
    response = client.patch(f"/api/personas/{persona}", headers=admin, json=team)
    assert response.status_code == 409
    bobs = login(client, sql, "bob@example.com")
    assert "report.md" not in client.get(f"/api/personas/{persona}", headers=bobs).text


def test_versions_built_from_sources_you_cant_open_are_kept_from_you(client, sql, model) -> None:
    jane, admin, persona, alex, alex_login = alexs_report_persona(client, sql, model)
    report = sql("SELECT id FROM documents WHERE filename = 'report.md'").scalar_one()
    shown = client.get(f"/api/personas/{persona}/revisions", headers=jane).json()
    assert [r["source_document_ids"] for r in shown] == [[report]]  # what it was built from

    # nothing is live yet, so an admin can add bob, but that version isn't shown to him
    bob = sql("SELECT id FROM employees WHERE full_name = 'Bob Reynolds'").scalar_one()
    team = {"kind": "team", "contributor_ids": [alex, bob]}
    assert client.patch(f"/api/personas/{persona}", headers=admin, json=team).status_code == 200
    bobs = login(client, sql, "bob@example.com")
    assert client.get(f"/api/personas/{persona}/revisions", headers=bobs).json() == []
    # he can't sign it off, and it can't go live while he's behind the persona
    step(client, jane, persona, "draft/submit")
    seen = sql("SELECT updated_at FROM persona_revisions").scalar_one().isoformat()
    assert review(client, bobs, persona, "approve", seen=seen).status_code == 403
    assert review(client, alex_login, persona, "approve").status_code == 200
    response = step(client, jane, persona, "publish")
    assert response.json()["detail"].startswith("It uses sources some of the people")


def test_with_nobody_behind_it_yet_only_public_sources_are_used(client, sql, model) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    # no owner account and a contributor without one: anyone who joins later would see it
    nobody = sql("INSERT INTO employees (full_name) VALUES ('Pat') RETURNING id").scalar_one()
    private, public = add_doc(sql, nobody, "private"), add_doc(sql, nobody)
    section(sql, private, "Private text.")
    section(sql, public, "Public text.")
    persona = add_persona(
        sql,
        "Pat",
        None,
        published=False,
        visibility="private",
        contributors=[nobody],
        sources=[private, public],
    )

    assert generate(client, admin, persona).status_code == 200
    assert "Public text." in model.sent[0] and "Private text." not in model.sent[0]


def test_nothing_approved_is_a_409_without_a_model_call(client, sql, model) -> None:
    jane = login(client, sql, "jane@example.com")
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(sql, "Empty", owner, published=False)

    response = generate(client, jane, persona)
    assert response.status_code == 409
    assert response.json()["detail"].startswith("Nothing approved to build from yet")
    assert model.sent == []


def test_only_the_owner_or_an_admin_can_generate(client, sql, model) -> None:
    _, _, persona = bobs_persona(client, sql)
    bob = login(client, sql, "bob@example.com")  # behind the persona, but doesn't own it
    assert generate(client, bob, persona).status_code == 403

    admin = login(client, sql, "admin@example.com", role="admin")
    assert generate(client, admin, persona).status_code == 200


def test_generating_replaces_the_draft_unless_it_changed_or_is_in_review(
    client, sql, model
) -> None:
    jane, _, persona = bobs_persona(client, sql)
    first = generate(client, jane, persona).json()
    # a page loaded before that save is stale
    assert generate(client, jane, persona, updated_at="2000-01-01T00:00:00Z").status_code == 409

    model.reply = draft(overview="Rewritten.")
    again = generate(client, jane, persona, updated_at=first["updated_at"]).json()
    assert "Rewritten." in again["profile"] and again["number"] == 1

    sql("UPDATE persona_revisions SET status = 'in_review', submitted_at = now()")
    sent = len(model.sent)
    assert generate(client, jane, persona).status_code == 409
    assert len(model.sent) == sent


def test_a_failed_model_call_saves_nothing(client, sql, model) -> None:
    jane, _, persona = bobs_persona(client, sql)
    model.reply = RuntimeError("model is down")

    assert generate(client, jane, persona).status_code == 502
    assert revisions(client, jane, persona) == []


# connections to the test database sitting in an open transaction, doing nothing
IDLE = (
    "SELECT count(*) FROM pg_stat_activity"
    " WHERE datname = current_database() AND state = 'idle in transaction'"
)


def test_no_connection_is_held_while_the_model_writes(client, sql, model) -> None:
    jane, _, persona = bobs_persona(client, sql)
    held = []
    model.meanwhile = lambda: held.append(sql(IDLE).scalar_one())

    response = generate(client, jane, persona)
    assert response.status_code == 200
    # the request gave its connection back before the call, and saved on a fresh one after
    assert held == [0]
    assert revisions(client, jane, persona) == [(1, "draft", response.json()["profile"])]


BOB_TURNS = [
    (QUESTION, ANSWER, 0),
    (
        "How do you decide whether to bid?",
        "I score every pursuit on four gates: relationship, scope clarity, competitive "
        "position and margin. If we didn't help shape the RFP and the scope is vague, I walk "
        "away early.",
        0,
    ),
]


@pytest.mark.live
def test_live_draft_never_credits_the_interviewer(client, sql) -> None:
    """The real model. The first question claims Bob designed the Kestrel Bridge foundations;
    his answer ignores it, so the draft must never credit it to him. Listing it as a gap (not
    established) is fine. Prints the draft to read.
    Run with: uv run pytest -m live -s tests/test_persona_draft.py"""
    settings = Settings()
    if llm.azure_key(settings) is None:
        pytest.skip("needs AZURE_OPENAI_BASE_URL and AZURE_OPENAI_API_KEY in backend/.env")
    app.dependency_overrides[get_settings] = lambda: settings
    jane = login(client, sql, "jane@example.com")
    login(client, sql, "bob@example.com")
    bob = linked_profile(sql, "bob@example.com", "Bob Reynolds")
    interview(sql, bob, "bob@example.com", BOB_TURNS)
    owner = user_id(sql, "jane@example.com")
    persona = add_persona(sql, "Bob", owner, published=False, contributors=[bob])

    profile = generate(client, jane, persona).json()["profile"]
    print("\n" + profile)
    credited = profile.split("## Gaps")[0]  # overview, knowledge, decisions and style
    assert "Kestrel" not in credited
    assert "**Bob Reynolds**" in credited  # his answers were credited to him
    assert not re.search(r"\b[ADS]\d+\b", credited)  # no evidence ids left in the text
