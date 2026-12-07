"""The insight panels of the analytics summary: reply outcomes, the previous period, the daily
chart, active users, response times, knowledge gaps, citations, pilot measures, the review
pipeline, retained knowledge, adoption and conversation depth.

Chats go through /api/chat with the fake model from the `reply` fixture, then raw SQL backdates
rows or sets what a test needs (durations, interview summaries, persona versions)."""

import json
import uuid
from datetime import UTC, date, datetime, time, timedelta

from app.main import app
from app.services.retrieval import get_search
from tests.test_analytics import summary
from tests.test_chats import add_employee, ask, user_id
from tests.test_documents import login
from tests.test_personas import add_persona

# helpers


def today() -> date:
    return datetime.now(UTC).date()


def at(day: date, hour=12, minute=0, second=0, microsecond=0) -> datetime:
    """A moment on a UTC calendar day (noon by default, well clear of the day's edges)."""
    return datetime.combine(day, time(hour, minute, second, microsecond), UTC)


def days_ago(n: int, hour=12) -> datetime:
    return at(today() - timedelta(days=n), hour)


def move(sql, chat, when, role=None) -> None:
    """Backdate a chat's messages (or only its questions or replies) to one moment."""
    sql(
        "UPDATE chat_messages SET created_at = :t "
        "WHERE conversation_id = :c AND (CAST(:r AS text) IS NULL OR role = :r)",
        t=when,
        c=chat,
        r=role,
    )


def says(reply, text="Because clay.", sources=None, end="done") -> None:
    """What the fake model streams next: an optional metadata event with sources, the text,
    then "done", an "error", or nothing at all (end=None: the asker left, so it's cancelled)."""
    events = [{"type": "metadata", "sources": sources}] if sources is not None else []
    events.append({"type": "token", "content": text})
    if end == "done":
        events.append({"type": "done"})
    elif end == "error":
        events.append({"type": "error", "message": "boom"})
    reply[:] = events


def ask_unanswerable(client, headers, question, chat, **extra):
    """The search finds nothing relevant, so the reply is the fixed no-answer one."""

    async def nothing(user, question, employee_id, persona_id=None):
        return []

    app.dependency_overrides[get_search] = lambda: nothing
    try:
        return ask(client, headers, question, chat, **extra)
    finally:
        app.dependency_overrides[get_search] = lambda: None


def set_duration(sql, chat, ms) -> None:
    sql(
        "UPDATE chat_messages SET duration_ms = :d"
        " WHERE conversation_id = :c AND role = 'assistant'",
        d=ms,
        c=chat,
    )


def set_usage(sql, chat, *ms) -> None:
    """Each reply's usage_ms, in the order the replies were saved."""
    replies = sql(
        "SELECT id FROM chat_messages WHERE conversation_id = :c AND role = 'assistant'"
        " ORDER BY id",
        c=chat,
    ).scalars()
    for row, value in zip(replies.all(), ms, strict=True):
        sql("UPDATE chat_messages SET usage_ms = :u WHERE id = :i", u=value, i=row)


def profile(sql, email: str, name: str) -> int:
    """The employee profile of a login (what makes them a persona contributor)."""
    return sql(
        "INSERT INTO employees (full_name, user_id) VALUES (:n, :u) "
        "ON CONFLICT (user_id) DO UPDATE SET full_name = EXCLUDED.full_name RETURNING id",
        n=name,
        u=user_id(sql, email),
    ).scalar_one()


def add_doc(sql, title: str, confidentiality="public", filename="doc.md") -> int:
    return sql(
        "INSERT INTO documents (employee_id, filename, title, raw_path, confidentiality, status)"
        " VALUES (:e, :f, :t, '/x/doc.md', :c, 'indexed') RETURNING id",
        e=add_employee(sql, f"Author of {title or filename}"),
        f=filename,
        t=title,
        c=confidentiality,
    ).scalar_one()


def source(rank: int, *documents: int) -> dict:
    """A saved source: one document for a section, several for a summary."""
    return {"rank": rank, "document_id": documents[0], "document_ids": list(documents)}


def add_revision(
    sql, persona, number, status="draft", created=None, submitted=None, reviewed=None, sources=()
) -> int:
    return sql(
        "INSERT INTO persona_revisions"
        " (persona_id, number, status, created_at, submitted_at, reviewed_at, source_document_ids)"
        " VALUES (:p, :n, CAST(:s AS persona_review_status), coalesce(:c, now()), :sub, :rev,"
        " CAST(:docs AS bigint[])) RETURNING id",
        p=persona,
        n=number,
        s=status,
        c=created,
        sub=submitted,
        rev=reviewed,
        docs=list(sources),
    ).scalar_one()


def publish(sql, persona, revision) -> None:
    sql(
        "UPDATE personas SET published_revision_id = :r, published_at = now() WHERE id = :p",
        r=revision,
        p=persona,
    )


def add_interview(sql, owner, ended=None, summary=None, **columns) -> uuid.UUID:
    """An interview row. ended makes it completed (the schema needs both or neither) and
    starts it two hours earlier (it can't end before it began)."""
    values = {"interview_id": uuid.uuid4(), "user_id": owner, **columns}
    casts = {}
    if ended is not None:
        values |= {
            "status": "completed",
            "ended_at": ended,
            "created_at": ended - timedelta(hours=2),
        }
        casts["status"] = "interview_status"
    if summary is not None:
        values["summary"] = json.dumps(summary)
        casts["summary"] = "jsonb"
    params = ", ".join(f"CAST(:{k} AS {casts[k]})" if k in casts else f":{k}" for k in values)
    sql(f"INSERT INTO interviews ({', '.join(values)}) VALUES ({params})", **values)
    return values["interview_id"]


ZERO_OUTCOMES = {"answered": 0, "no_answer": 0, "error": 0, "cancelled": 0}
ZERO_DEPTH = {
    "conversations": 0,
    "single_turn": 0,
    "multi_turn": 0,
    "avg_questions": None,
    "short": 0,
    "medium": 0,
    "long": 0,
}


# outcomes, active users and the previous period


def test_outcomes_count_every_reply_and_active_users_follow_scope(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    bob = login(client, sql, "bob@example.com")
    ask(client, jane, "Why piles?", uuid.uuid4())
    ask(client, jane, "Why clay?", uuid.uuid4())
    ask_unanswerable(client, jane, "Who owns the permit?", uuid.uuid4())
    says(reply, "Part", end="error")
    ask(client, jane, "First failure", uuid.uuid4())
    ask(client, jane, "Second failure", uuid.uuid4())
    says(reply, "Half", end=None)
    ask(client, jane, "Stopped", uuid.uuid4())
    says(reply)
    ask(client, boss, "Drainage?", uuid.uuid4())
    bobs = uuid.uuid4()
    ask(client, bob, "Grading?", bobs)
    # the route really saved each kind of reply
    saved = dict(
        sql(
            "SELECT status, count(*) FROM chat_messages WHERE role = 'assistant' GROUP BY status"
        ).all()
    )
    assert saved == {"complete": 4, "no_answer": 1, "error": 2, "cancelled": 1}

    own = summary(client, jane).json()
    assert own["outcomes"] == {"answered": 2, "no_answer": 1, "error": 2, "cancelled": 1}
    # cancelled isn't a request; no-answers and errors are requests that weren't answered
    assert (own["requests"], own["answered"], own["answered_rate"]) == (5, 2, 0.4)
    assert own["active_users"] == 1

    admin = summary(client, boss).json()
    assert admin["outcomes"] == {"answered": 4, "no_answer": 1, "error": 2, "cancelled": 1}
    assert (admin["requests"], admin["answered"]) == (7, 4)
    assert admin["active_users"] == 3
    # bob's only chat leaves the range: he isn't active any more
    move(sql, bobs, days_ago(40))
    admin = summary(client, boss).json()
    assert admin["active_users"] == 2
    assert admin["outcomes"]["answered"] == 3


def test_persona_requests_leave_out_stopped_replies(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    geo = add_persona(sql, "Geotechnical Engineering Guide")
    ask(client, jane, "Piles?", uuid.uuid4(), persona_id=geo)
    ask_unanswerable(client, jane, "Permit?", uuid.uuid4(), persona_id=geo)
    says(reply, "Part", end="error")
    ask(client, jane, "Pump?", uuid.uuid4(), persona_id=geo)
    says(reply, "Half", end=None)
    ask(client, jane, "Grading?", uuid.uuid4(), persona_id=geo)

    [row] = summary(client, jane).json()["persona_users"]
    # complete, no-answer and error are requests, the stopped one isn't
    assert (row["requests"], row["answered"], row["answered_rate"]) == (3, 1, 1 / 3)
    assert row["messages"] == 8
    # the error is one of those requests; the no-answer and the stopped reply aren't errors
    assert row["errors"] == 1


def test_persona_errors_follow_scope_and_range(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    geo = add_persona(sql, "Geotechnical Engineering Guide")
    says(reply, "Part", end="error")
    ask(client, jane, "Pump?", uuid.uuid4(), persona_id=geo)
    ask(client, jane, "Again?", uuid.uuid4(), persona_id=geo)
    old = uuid.uuid4()
    ask(client, jane, "Long ago?", old, persona_id=geo)
    move(sql, old, days_ago(40))  # outside the range
    ask(client, boss, "Drainage?", uuid.uuid4(), persona_id=geo)
    says(reply)
    ask(client, boss, "Grading?", uuid.uuid4(), persona_id=geo)

    [own] = summary(client, jane).json()["persona_users"]
    assert (own["requests"], own["answered"], own["errors"]) == (2, 0, 2)
    by_user = {r["user"]: r for r in summary(client, boss).json()["persona_users"]}
    assert {name: (r["requests"], r["errors"]) for name, r in by_user.items()} == {
        "Jane": (2, 2),
        "Boss": (2, 1),
    }


def test_previous_period_is_the_equally_long_stretch_just_before(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    geo = add_persona(sql, "Geotechnical Engineering Guide")
    first = today() - timedelta(days=6)  # days=7 covers first..today
    before_first, before_last = first - timedelta(days=7), first - timedelta(days=1)

    # current period: one now, one at the very first moment of the range
    ask(client, jane, "Now", uuid.uuid4())
    edge = uuid.uuid4()
    ask(client, jane, "At the start", edge)
    move(sql, edge, at(first, 0))
    # previous period: the last microsecond before the range, its first moment, a no-answer,
    # a stopped reply and a persona chat
    chats = {name: uuid.uuid4() for name in ("last", "start", "stopped", "geo", "boss", "older")}
    ask(client, jane, "Just before", chats["last"])
    move(sql, chats["last"], at(first, 0) - timedelta(microseconds=1))
    ask_unanswerable(client, jane, "Unanswerable", chats["start"])
    move(sql, chats["start"], at(before_first, 0))
    says(reply, "Half", end=None)
    ask(client, jane, "Stopped", chats["stopped"])
    move(sql, chats["stopped"], days_ago(10))
    says(reply)
    ask(client, jane, "Persona", chats["geo"], persona_id=geo)
    move(sql, chats["geo"], days_ago(10))
    ask(client, boss, "Boss", chats["boss"])
    move(sql, chats["boss"], days_ago(9))
    # before both periods: the last second of the day before the previous period
    ask(client, jane, "Too old", chats["older"])
    move(sql, chats["older"], at(before_first - timedelta(days=1), 23, 59, 59))

    def usage(who=None):
        return sql(
            "SELECT coalesce(sum(m.usage_ms), 0) FROM chat_messages m"
            " JOIN chat_conversations c ON c.id = m.conversation_id"
            " WHERE m.created_at >= :a AND m.created_at < :b"
            " AND (CAST(:u AS uuid) IS NULL OR c.user_id = :u)",
            a=at(before_first, 0),
            b=at(first, 0),
            u=who,
        ).scalar_one()

    own = summary(client, jane, days=7).json()
    assert (own["conversations"], own["requests"], own["answered"]) == (2, 2, 2)
    assert own["used_personas"] == 0
    previous = own["previous"]
    assert (previous["from"], previous["to"]) == (str(before_first), str(before_last))
    assert previous == {
        "from": str(before_first),
        "to": str(before_last),
        "conversations": 4,
        "requests": 3,  # the stopped reply isn't one
        "answered": 2,
        "answered_rate": 2 / 3,
        "usage_ms": usage(user_id(sql, "jane@example.com")),
        "used_personas": 1,
        "active_users": 1,
    }
    assert previous["usage_ms"] > 0

    admin = summary(client, boss, days=7).json()
    assert admin["conversations"] == 2  # boss's chat is in the previous period only
    previous = admin["previous"]
    assert (previous["conversations"], previous["requests"], previous["answered"]) == (5, 4, 3)
    assert (previous["answered_rate"], previous["active_users"]) == (0.75, 2)
    assert previous["usage_ms"] == usage() > 0

    # nothing at all before the range: previous is zeros, with no rate
    empty = summary(client, login(client, sql, "carl@example.com"), days=7).json()["previous"]
    assert empty["conversations"] == 0 and empty["answered_rate"] is None


# the daily chart


def test_daily_series_has_every_utc_day_with_zeros(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    day = [today() - timedelta(days=n) for n in range(8)]  # day[0] is today

    ask(client, jane, "Answered today", uuid.uuid4())
    ask_unanswerable(client, jane, "Unanswerable today", uuid.uuid4())
    ask(client, boss, "Someone else's", uuid.uuid4())  # not in jane's chart
    says(reply, "Part", end="error")
    failed = uuid.uuid4()
    ask(client, jane, "Failed at midnight", failed)
    move(sql, failed, at(day[2], 0))  # the first moment of its UTC day
    says(reply, "Half", end=None)
    stopped = uuid.uuid4()
    ask(client, jane, "Stopped", stopped)
    move(sql, stopped, days_ago(1))
    says(reply)
    late = uuid.uuid4()
    ask(client, jane, "Just before midnight", late)
    move(sql, late, at(day[3], 23, 59, 59, 999999))  # the last moment of its UTC day
    # asked just before midnight, answered just after: one chat on both days
    spanning = uuid.uuid4()
    ask(client, jane, "Across midnight", spanning)
    move(sql, spanning, at(day[5], 23, 59, 59), role="user")
    move(sql, spanning, at(day[4], 0, 0, 1), role="assistant")
    outside = uuid.uuid4()
    ask(client, jane, "Day before the range", outside)
    move(sql, outside, at(day[7], 23, 59, 59))

    rows = summary(client, jane, days=7).json()["daily"]

    def counts(conversations=0, questions=0, answered=0, unanswered=0):
        return (conversations, questions, answered, unanswered)

    assert [r["day"] for r in rows] == [str(d) for d in reversed(day[:7])]
    assert {
        r["day"]: (r["conversations"], r["questions"], r["answered"], r["unanswered"]) for r in rows
    } == {
        str(day[6]): counts(),
        # questions are requests dated by their reply: the question asked before midnight
        # counts on the day it was answered
        str(day[5]): counts(conversations=1),
        str(day[4]): counts(1, 1, 1, 0),
        str(day[3]): counts(1, 1, 1, 0),
        str(day[2]): counts(1, 1, 0, 1),  # an error is unanswered
        str(day[1]): counts(conversations=1),  # a stopped reply isn't a question at all
        str(day[0]): counts(2, 2, 1, 1),  # a no-answer is unanswered
    }
    # the chart adds up to the tiles: every question was answered or not, and the range's
    # questions are its requests, the stopped reply left out of both
    assert all(r["questions"] == r["answered"] + r["unanswered"] for r in rows)
    week = summary(client, jane, days=7).json()
    assert sum(r["questions"] for r in rows) == week["requests"] == 5

    # every day of a longer range is there, in order, ending today
    month = summary(client, jane, days=30).json()["daily"]
    assert [r["day"] for r in month] == [
        str(today() - timedelta(days=n)) for n in range(29, -1, -1)
    ]
    assert summary(client, jane, days=1).json()["daily"] == [
        {"day": str(today()), "conversations": 2, "questions": 2, "answered": 1, "unanswered": 1}
    ]
    admin_today = summary(client, boss, days=1).json()["daily"][0]
    assert (admin_today["conversations"], admin_today["answered"]) == (3, 2)


# response times


def test_response_times_measure_only_answered_replies(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    for ms in (100, 200, 300, 400, 1000):
        chat = uuid.uuid4()
        ask(client, jane, f"Took {ms}", chat)
        set_duration(sql, chat, ms)
    unmeasured = uuid.uuid4()
    ask(client, jane, "No duration saved", unmeasured)
    set_duration(sql, unmeasured, None)
    # quick replies that didn't answer: none of them count
    missed = uuid.uuid4()
    ask_unanswerable(client, jane, "Nothing found", missed)
    set_duration(sql, missed, 5)
    says(reply, "Part", end="error")
    failed = uuid.uuid4()
    ask(client, jane, "Failed", failed)
    set_duration(sql, failed, 5)
    says(reply, "Half", end=None)
    stopped = uuid.uuid4()
    ask(client, jane, "Stopped", stopped)
    set_duration(sql, stopped, 5)
    says(reply)
    slow = uuid.uuid4()
    ask(client, boss, "Slow one", slow)
    set_duration(sql, slow, 50_000)

    # percentile_cont over 100, 200, 300, 400, 1000: the 95th is 80% of the way to 1000
    assert summary(client, jane).json()["response_times"] == {
        "replies_measured": 5,
        "median_ms": 300,
        "p95_ms": 880,
    }
    # with boss's reply: six values, so the median is between 300 and 400
    assert summary(client, boss).json()["response_times"] == {
        "replies_measured": 6,
        "median_ms": 350,
        "p95_ms": 37_750,
    }
    # leaving the range drops it
    move(sql, slow, days_ago(40))
    assert summary(client, boss).json()["response_times"]["replies_measured"] == 5
    # nobody answered: nothing to measure
    carl = login(client, sql, "carl@example.com")
    assert summary(client, carl).json()["response_times"] == {
        "replies_measured": 0,
        "median_ms": None,
        "p95_ms": None,
    }


def test_a_regenerated_answer_keeps_its_own_time_and_adds_to_time_in_chat(
    client, sql, reply
) -> None:
    jane = login(client, sql, "jane@example.com")
    chat = uuid.uuid4()
    ask(client, jane, "Piles?", chat)
    # the first try was slow
    set_duration(sql, chat, 30_000)
    set_usage(sql, chat, 30_000)
    sql("UPDATE chat_conversations SET usage_ms = 30000 WHERE id = :c", c=chat)
    first = sql(
        "SELECT message_id FROM chat_messages WHERE conversation_id = :c AND role = 'assistant'",
        c=chat,
    ).scalar_one()

    says(reply, "Clay, this time.")
    assert ask(client, jane, "Piles?", chat, regenerate_message_id=str(first)).status_code == 200

    # still one reply, now with the new answer's quick time, and the extra time added on top
    duration, usage = sql(
        "SELECT duration_ms, usage_ms FROM chat_messages"
        " WHERE conversation_id = :c AND role = 'assistant'",
        c=chat,
    ).one()
    assert duration < 30_000
    assert usage >= 30_000 + duration
    chat_usage = sql("SELECT usage_ms FROM chat_conversations WHERE id = :c", c=chat).scalar_one()
    assert chat_usage == usage
    times = summary(client, jane).json()["response_times"]
    assert times["replies_measured"] == 1
    assert times["median_ms"] == duration


# knowledge gaps


def test_unanswered_questions_pair_each_no_answer_with_its_question(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    geo = add_persona(sql, "Geotechnical Engineering Guide")
    hidden = add_persona(sql, "Hidden Guide")

    # in one chat: answered, unanswered, answered. only the middle question is a gap
    chat = uuid.uuid4()
    ask(client, jane, "What did the handover cover?", chat)
    ask_unanswerable(client, jane, "Who signed the permit?", chat)
    ask(client, jane, "And the drainage design?", chat)
    # the same question worded differently, in a chat with no persona: one group of two
    ask_unanswerable(client, jane, "who signed  the PERMIT", uuid.uuid4())
    # an error isn't a gap: the knowledge may be there
    says(reply, "Part", end="error")
    ask(client, jane, "Why did the pump fail?", uuid.uuid4())
    says(reply)
    ask_unanswerable(client, jane, "What is the pile depth?", uuid.uuid4(), persona_id=geo)
    ask_unanswerable(client, jane, "Who reviews the slope report?", uuid.uuid4(), persona_id=hidden)
    # jane loses sight of that persona, so it isn't named to her any more
    sql("UPDATE personas SET visibility = 'private' WHERE id = :p", p=hidden)
    old = uuid.uuid4()
    ask_unanswerable(client, jane, "An old unanswered question", old)
    move(sql, old, days_ago(40))
    secret = "Who approved the budget overrun?"
    ask_unanswerable(client, boss, secret, uuid.uuid4())

    gaps = summary(client, jane).json()["gaps"]
    # 3 different questions (the two permit wordings are one), not 4 replies
    assert gaps["unanswered_total"] == 3
    assert [
        (q["question"], q["asks"], q["persona_id"], q["persona"], q["persona_kind"])
        for q in gaps["unanswered"]
    ] == [
        # the latest wording stands for the group
        ("who signed  the PERMIT", 2, None, "All documents", None),
        # ties on asks: the most recent first. a hidden persona's kind is hidden like its name
        ("Who reviews the slope report?", 1, hidden, "Unavailable persona", None),
        ("What is the pile depth?", 1, geo, "Geotechnical Engineering Guide", "team"),
    ]
    assert all(q["last_asked"] for q in gaps["unanswered"])
    # a regular user never sees someone else's unanswered questions
    assert secret not in {q["question"] for q in gaps["unanswered"]}

    everyone = summary(client, boss).json()["gaps"]
    assert everyone["unanswered_total"] == 4
    assert [(q["question"], q["asks"], q["persona"]) for q in everyone["unanswered"]] == [
        ("who signed  the PERMIT", 2, "All documents"),
        (secret, 1, "All documents"),
        ("Who reviews the slope report?", 1, "Hidden Guide"),  # admins see every persona
        ("What is the pile depth?", 1, "Geotechnical Engineering Guide"),
    ]
    # the longer range picks up the old one
    assert summary(client, jane, days=90).json()["gaps"]["unanswered_total"] == 4


def test_unanswered_question_is_one_row_across_personas(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    geo = add_persona(sql, "Geotechnical Engineering Guide")
    civil = add_persona(sql, "Civil Engineering Guide")
    # one question missed 3 times across two personas, another missed twice by one persona
    for persona in (geo, civil, civil):
        ask_unanswerable(
            client, jane, "Who signed off the slope report?", uuid.uuid4(), persona_id=persona
        )
    for _ in range(2):
        ask_unanswerable(
            client, jane, "What was the pile load test result?", uuid.uuid4(), persona_id=geo
        )

    gaps = summary(client, jane).json()["gaps"]
    assert gaps["unanswered_total"] == 2
    # the spread out one still comes first, named after the persona that missed it most
    assert [(q["question"], q["asks"], q["persona"]) for q in gaps["unanswered"]] == [
        ("Who signed off the slope report?", 3, "Civil Engineering Guide"),
        ("What was the pile load test result?", 2, "Geotechnical Engineering Guide"),
    ]


def test_unanswered_questions_are_capped_at_five_but_all_counted(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    for n in range(7):
        ask_unanswerable(client, jane, f"Unanswerable question number {n}", uuid.uuid4())
    # chat, not missing knowledge: under three words, or no words at all
    ask_unanswerable(client, jane, "Hi there", uuid.uuid4())
    ask_unanswerable(client, jane, "?!", uuid.uuid4())
    gaps = summary(client, jane).json()["gaps"]
    assert gaps["unanswered_total"] == 7
    assert len(gaps["unanswered"]) == 5
    assert {"Hi there", "?!"}.isdisjoint(q["question"] for q in gaps["unanswered"])


def test_interview_gaps_come_from_summaries_in_scope(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    jane_id, boss_id = user_id(sql, "jane@example.com"), user_id(sql, "boss@example.com")
    # named after the person interviewed (their employee profile), not the interview's title
    add_interview(
        sql,
        jane_id,
        ended=days_ago(1),
        employee_id=add_employee(sql, "Jordan Lee"),
        subject="Handover",
        summary=[
            {"topic": "Foundations", "gaps": ["Pile depth", "   "]},  # a blank gap is skipped
            {"topic": "Drainage", "gaps": []},
            {"gaps": ["Who to call"]},  # no topic name
        ],
    )
    # still in progress: it "ended" when last updated. no profile: named after who ran it
    add_interview(
        sql,
        jane_id,
        subject="Site walk",
        updated_at=days_ago(2),
        summary=[
            {"topic": "Permits", "gaps": "none"},  # gaps not a list: ignored, not a crash
            {"topic": "Soil", "gaps": ["Clay limits"]},
        ],
    )
    # malformed summaries are skipped without breaking the query
    add_interview(sql, jane_id, ended=days_ago(1), summary={"gaps": ["Not a list"]})
    add_interview(sql, jane_id, ended=days_ago(1), summary=["just text", 5, None])
    add_interview(sql, jane_id, ended=days_ago(1), summary=None)
    # ended before the range
    add_interview(sql, jane_id, ended=days_ago(40), summary=[{"topic": "Old", "gaps": ["Old"]}])
    # someone else's. with a blank name the title names it, and with no title "Interview" does
    sql("UPDATE users SET name = ' ' WHERE user_id = :u", u=boss_id)
    budget = [{"topic": "Budget", "gaps": ["Q4"]}]
    add_interview(sql, boss_id, ended=days_ago(3), subject="Budget review", summary=budget)
    add_interview(sql, boss_id, ended=days_ago(4), subject=" ", summary=budget)

    gaps = summary(client, jane).json()["gaps"]
    assert gaps["interview_gaps_total"] == 3
    found = [(g["subject"], g["topic"], g["gap"]) for g in gaps["interview_gaps"]]
    # the most recently ended interview first
    assert found[0][0] == "Jordan Lee"
    assert sorted(found) == [
        ("Jane", "Soil", "Clay limits"),
        ("Jordan Lee", "Foundations", "Pile depth"),
        ("Jordan Lee", "Interview", "Who to call"),
    ]
    assert gaps["unanswered_total"] == 0

    everyone = summary(client, boss).json()["gaps"]
    assert everyone["interview_gaps_total"] == 5
    # boss's two ended last, so they're last in the sample
    assert [(g["subject"], g["gap"]) for g in everyone["interview_gaps"][-2:]] == [
        ("Budget review", "Q4"),
        ("Interview", "Q4"),
    ]
    assert summary(client, jane, days=90).json()["gaps"]["interview_gaps_total"] == 4


# citations


def test_citations_count_what_answers_cite_and_what_they_never_do(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    alpha, bravo, delta = add_doc(sql, "Alpha"), add_doc(sql, "Bravo"), add_doc(sql, "Delta")
    charlie = add_doc(sql, "Charlie", confidentiality="private")  # jane can't open it
    echo = add_doc(sql, "Echo")
    foxtrot, golf = add_doc(sql, "Foxtrot"), add_doc(sql, "Golf")
    # published personas and the documents they answer from (persona_sources, like retrieval).
    # what the live version was built from doesn't matter
    project = add_persona(sql, "Project Guide", sources=[alpha, bravo, delta, charlie])
    sql(
        "UPDATE persona_revisions SET source_document_ids = :d WHERE persona_id = :p",
        d=[golf],
        p=project,
    )
    # jane never chats with it
    add_persona(sql, "Quality Guide", sources=[echo, foxtrot])
    # an unpublished persona's sources aren't counted
    draft = add_persona(sql, "Draft Guide", published=False, sources=[golf])
    add_revision(sql, draft, 1, sources=[golf])

    # cites [1] and [3]: bravo was retrieved but not cited, charlie is cited but hidden from jane
    says(reply, "Piles [1] and clay [3].", [source(1, alpha), source(2, bravo), source(3, charlie)])
    ask(client, jane, "Piles?", uuid.uuid4(), persona_id=project)
    # no markers at all (saved before inline citations): every source counts, including one
    # saved before sources kept document_ids
    says(reply, "No markers here.", [{"rank": 1, "document_id": alpha}, source(2, bravo)])
    ask(client, jane, "Clay?", uuid.uuid4())
    # a summary source stands for each of its documents
    says(reply, "From the summary [1].", [source(1, alpha, echo)])
    ask(client, jane, "Summary?", uuid.uuid4())
    # replies that didn't finish don't cite anything
    says(reply, "Partial [1]", [source(1, delta)], end="error")
    ask(client, jane, "Failed", uuid.uuid4())
    says(reply, "Half [1]", [source(1, delta)], end=None)
    ask(client, jane, "Stopped", uuid.uuid4())
    # only a document jane can't open: not an answer with citations for her
    says(reply, "Only the private one [1].", [source(1, charlie)])
    ask(client, jane, "Private?", uuid.uuid4())
    # outside the range
    says(reply, "Old [1].", [source(1, delta)])
    old = uuid.uuid4()
    ask(client, jane, "Old?", old)
    move(sql, old, days_ago(40))
    # someone else's answer
    says(reply, "Drainage [1].", [source(1, bravo)])
    ask(client, boss, "Drainage?", uuid.uuid4())

    own = summary(client, jane).json()["citations"]
    assert own["answers_with_citations"] == 3
    assert [(d["document_id"], d["title"], d["answers"]) for d in own["cited"]] == [
        (alpha, "Alpha", 3),
        # ties: the most recently cited first
        (echo, "Echo", 1),
        (bravo, "Bravo", 1),
    ]
    assert all(d["last_cited"] for d in own["cited"])
    # project guide's sources jane can open: alpha, bravo, delta. delta was never cited
    assert (own["sources"], own["sources_cited"]) == (3, 2)
    assert own["never_cited"] == [
        {
            "document_id": delta,
            "title": "Delta",
            "persona_id": project,
            "persona": "Project Guide",
            "persona_kind": "team",
        }
    ]
    assert charlie not in {d["document_id"] for d in own["cited"] + own["never_cited"]}

    everyone = summary(client, boss).json()["citations"]
    assert everyone["answers_with_citations"] == 5
    assert [(d["document_id"], d["answers"]) for d in everyone["cited"]] == [
        (alpha, 3),
        (bravo, 2),  # boss's answer is the latest
        (charlie, 2),
        (echo, 1),
    ]
    # every published persona: alpha, bravo, charlie, delta, echo, foxtrot (golf's is a draft)
    assert (everyone["sources"], everyone["sources_cited"]) == (6, 4)
    assert [(d["document_id"], d["persona"]) for d in everyone["never_cited"]] == [
        (delta, "Project Guide"),
        (foxtrot, "Quality Guide"),
    ]


# pilot measures


def test_pilot_measures(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    jane_id, boss_id = user_id(sql, "jane@example.com"), user_id(sql, "boss@example.com")

    # interview time: 30 and 45 minutes. elapsed 0 (before the clock existed) isn't measured
    add_interview(
        sql,
        jane_id,
        ended=days_ago(2),
        elapsed_ms=1_800_000,
        summary=[
            {"topic": "Foundations", "gaps": []},
            {"topic": "Drainage", "gaps": ["Pond sizing"]},
            {"topic": "Permits"},  # no gaps key: nothing missing
        ],
    )
    add_interview(
        sql,
        jane_id,
        ended=days_ago(3),
        elapsed_ms=2_700_000,
        # gaps not a list: unknown, so neither flagged nor fully captured. a stray string in
        # the list isn't a topic at all
        summary=[{"topic": "Soil", "gaps": "none"}, "loose", None],
    )
    add_interview(sql, jane_id, ended=days_ago(1), elapsed_ms=0)
    add_interview(sql, jane_id, ended=days_ago(40), elapsed_ms=600_000, summary=[{"topic": "Old"}])
    add_interview(sql, boss_id, ended=days_ago(1), elapsed_ms=600_000, summary=[{"topic": "Boss"}])

    # hours to draft: from confirming the interview to the persona's next version
    role = add_persona(sql, "Role Persona", published=False)
    # a version from an earlier interview, before this one was confirmed: doesn't count
    add_revision(
        sql, role, 1, "approved", days_ago(10), submitted=days_ago(10), reviewed=days_ago(10)
    )
    confirmed = days_ago(2, hour=8)
    add_interview(sql, jane_id, confirmed_at=confirmed, persona_id=role)
    add_revision(sql, role, 2, created=confirmed + timedelta(hours=4))
    individual = add_persona(sql, "Individual Persona", published=False)
    confirmed = days_ago(3, hour=6)
    add_interview(sql, jane_id, confirmed_at=confirmed, persona_id=individual)
    add_revision(sql, individual, 1, created=confirmed + timedelta(hours=10, minutes=20))
    # only an older version: no draft yet
    waiting = add_persona(sql, "Waiting Persona", published=False)
    add_revision(
        sql, waiting, 1, "approved", days_ago(5), submitted=days_ago(5), reviewed=days_ago(5)
    )
    add_interview(sql, jane_id, confirmed_at=days_ago(1), persona_id=waiting)
    # confirmed before the range
    old = add_persona(sql, "Old Persona", published=False)
    add_interview(sql, jane_id, confirmed_at=days_ago(40), persona_id=old)
    add_revision(sql, old, 1, created=days_ago(39))
    # boss's: an hour
    theirs = add_persona(sql, "Boss Persona", published=False)
    add_interview(sql, boss_id, confirmed_at=days_ago(1, hour=0), persona_id=theirs)
    add_revision(sql, theirs, 1, created=days_ago(1, hour=1))

    # published personas jane can see, and which of them answered her
    working = add_persona(sql, "Working Guide")
    add_persona(sql, "Idle Guide")
    private = add_persona(sql, "Private Guide", visibility="private")  # hidden from jane
    stumped = add_persona(sql, "Stumped Guide")
    # paused: published, but it answers no one, so it isn't counted
    paused = add_persona(sql, "Paused Guide")
    sql("UPDATE personas SET paused_at = now() WHERE id = :p", p=paused)
    ask(client, jane, "Piles?", uuid.uuid4(), persona_id=working)
    ask_unanswerable(client, jane, "Permit?", uuid.uuid4(), persona_id=stumped)
    ask(client, boss, "Budget?", uuid.uuid4(), persona_id=private)

    assert summary(client, jane).json()["pilot"] == {
        "interviews_measured": 2,
        "avg_interview_minutes": 37.5,
        "drafts_measured": 2,
        "median_hours_to_draft": 7.17,  # of 4 and 10h20m, to two decimals
        "topics_summarized": 4,
        "topics_fully_captured": 2,
        "published_personas": 3,
        "working_personas": 1,  # a no-answer isn't working
    }
    assert summary(client, boss).json()["pilot"] == {
        "interviews_measured": 3,
        "avg_interview_minutes": 28.3,  # (30 + 45 + 10) / 3
        "drafts_measured": 3,
        "median_hours_to_draft": 4.0,  # of 1, 4 and 10h20m
        "topics_summarized": 5,
        "topics_fully_captured": 3,
        "published_personas": 4,
        "working_personas": 2,
    }


# the review pipeline


def test_review_funnel_counts_each_persona_by_its_latest_version(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    jane_id, boss_id = user_id(sql, "jane@example.com"), user_id(sql, "boss@example.com")
    jane_profile = profile(sql, "jane@example.com", "Jane Doe")

    def decided(persona, number, status, submitted, hours):
        return add_revision(
            sql,
            persona,
            number,
            status,
            submitted=submitted,
            reviewed=submitted + timedelta(hours=hours),
        )

    # jane's: published and being edited again (latest is a draft); 4 hours in review
    edited = add_persona(sql, "Edited", owner=jane_id, published=False)
    publish(sql, edited, decided(edited, 1, "approved", days_ago(5, hour=6), 4))
    add_revision(sql, edited, 2)
    # boss owns it, jane is who it's built from: in review
    contributed = add_persona(
        sql, "Contributed", owner=boss_id, published=False, contributors=[jane_profile]
    )
    add_revision(sql, contributed, 1, "in_review", submitted=days_ago(1))
    # jane's: approved in 2h10m, not published
    approved = add_persona(sql, "Approved", owner=jane_id, published=False)
    decided(approved, 1, "approved", days_ago(3, hour=8), 130 / 60)
    # jane's: rejected before the range, so not in the average
    rejected = add_persona(sql, "Rejected", owner=jane_id, published=False)
    decided(rejected, 1, "rejected", days_ago(41), 30)
    # jane's, but no version yet: nothing to count
    add_persona(sql, "Empty", owner=jane_id, published=False)
    # not jane's: rejected in 6 hours
    other = add_persona(sql, "Other", owner=boss_id, published=False)
    decided(other, 1, "rejected", days_ago(2, hour=0), 6)
    # published and visible to jane, but she doesn't own or build it: still not hers to review
    shared = add_persona(sql, "Shared", owner=boss_id, published=False)
    publish(sql, shared, decided(shared, 1, "approved", days_ago(4, hour=0), 12))

    assert summary(client, jane).json()["review"] == {
        "draft": 1,
        "in_review": 1,
        "approved": 1,
        "rejected": 1,
        "published": 1,
        "avg_review_hours": 3.08,  # of 4 and 2h10m, to two decimals
        "reviews_measured": 2,
    }
    assert summary(client, boss).json()["review"] == {
        "draft": 1,
        "in_review": 1,
        "approved": 2,
        "rejected": 2,
        "published": 2,
        "avg_review_hours": 6.04,  # of 4, 2h10m, 6 and 12
        "reviews_measured": 4,
    }
    # the longer range includes the old rejection
    longer = summary(client, jane, days=90).json()["review"]
    assert (longer["reviews_measured"], longer["avg_review_hours"]) == (3, 12.06)


def test_review_hours_leave_out_imports_approved_on_the_spot(client, sql) -> None:
    boss = login(client, sql, "boss@example.com", role="admin")
    boss_id = user_id(sql, "boss@example.com")
    # an admin import is submitted and approved in the same moment
    imported = add_persona(sql, "Imported", owner=boss_id, published=False)
    moment = days_ago(2)
    publish(
        sql, imported, add_revision(sql, imported, 1, "approved", submitted=moment, reviewed=moment)
    )
    # a real review that took 5 hours
    reviewed = add_persona(sql, "Reviewed", owner=boss_id, published=False)
    add_revision(
        sql,
        reviewed,
        1,
        "approved",
        submitted=days_ago(3),
        reviewed=days_ago(3) + timedelta(hours=5),
    )

    review = summary(client, boss).json()["review"]
    assert (review["approved"], review["published"]) == (2, 1)
    assert (review["reviews_measured"], review["avg_review_hours"]) == (1, 5.0)


# retained knowledge


def test_retained_knowledge_counts_answers_from_departed_contributors(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")

    def colleague(name, left=True):
        email = f"{name.lower()}@example.com"
        login(client, sql, email)
        if left:
            sql("UPDATE users SET left_at = now() WHERE email = :e", e=email)
        return profile(sql, email, name)

    gone = [colleague(name) for name in ("Dana", "Ana", "Carl", "Bea")]
    still_here = colleague("Zed", left=False)
    retained = add_persona(sql, "Retained Guide", contributors=[*gone, still_here])
    hidden = add_persona(sql, "Hidden Guide", contributors=[colleague("Eve")])
    current = add_persona(sql, "Current Guide", contributors=[still_here])

    # nobody has answered yet
    assert summary(client, jane).json()["retained"] == {"answers": 0, "personas": 0, "people": []}

    chat = uuid.uuid4()
    ask(client, jane, "Piles?", chat, persona_id=retained)
    ask(client, jane, "And clay?", chat, persona_id=retained)
    ask_unanswerable(client, jane, "Permit?", uuid.uuid4(), persona_id=retained)  # not an answer
    old = uuid.uuid4()
    ask(client, jane, "Old", old, persona_id=retained)
    move(sql, old, days_ago(40))
    ask(client, jane, "Hidden?", uuid.uuid4(), persona_id=hidden)
    ask(client, jane, "Current?", uuid.uuid4(), persona_id=current)  # nobody on it has left
    # jane can no longer see the hidden guide, so its answer isn't counted for her
    sql("UPDATE personas SET visibility = 'private' WHERE id = :p", p=hidden)

    # up to three names, alphabetical
    assert summary(client, jane).json()["retained"] == {
        "answers": 2,
        "personas": 1,
        "people": ["Ana", "Bea", "Carl"],
    }
    assert summary(client, boss).json()["retained"] == {
        "answers": 3,
        "personas": 2,
        "people": ["Ana", "Bea", "Carl"],
    }
    # everyone comes back: nothing retained from departed colleagues any more
    sql("UPDATE users SET left_at = NULL")
    assert summary(client, boss).json()["retained"] == {"answers": 0, "personas": 0, "people": []}


def test_retained_knowledge_only_counts_answers_from_after_they_left(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    for email in ("dana@example.com", "ana@example.com"):
        login(client, sql, email)
    guide = add_persona(
        sql,
        "Shared Guide",
        contributors=[
            profile(sql, "dana@example.com", "Dana"),
            profile(sql, "ana@example.com", "Ana"),
        ],
    )
    sql("UPDATE users SET left_at = :t WHERE email = 'dana@example.com'", t=days_ago(20))
    sql("UPDATE users SET left_at = :t WHERE email = 'ana@example.com'", t=days_ago(5))
    # before either of them left: that was still them answering
    early = uuid.uuid4()
    ask(client, jane, "Piles?", early, persona_id=guide)
    move(sql, early, days_ago(25))
    assert summary(client, jane).json()["retained"] == {"answers": 0, "personas": 0, "people": []}
    # after dana left but while ana was still here: only dana's knowledge was kept
    middle = uuid.uuid4()
    ask(client, jane, "And clay?", middle, persona_id=guide)
    move(sql, middle, days_ago(10))
    assert summary(client, jane).json()["retained"] == {
        "answers": 1,
        "personas": 1,
        "people": ["Dana"],
    }


# adoption


def test_adoption_is_for_admins_with_monday_weeks(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    bob = login(client, sql, "bob@example.com")
    carl = login(client, sql, "carl@example.com")

    def asked(headers, when=None):
        chat = uuid.uuid4()
        ask(client, headers, "A question", chat)
        if when:
            move(sql, chat, when)

    # days=14: the previous period is 14 to 27 days ago
    asked(jane)
    asked(jane, days_ago(20))  # returning: also active in the previous period
    asked(bob, days_ago(3))  # new: his first question ever
    asked(boss, days_ago(20))  # previous period only: not active now
    asked(carl, days_ago(40))  # first asked long ago, so not new
    asked(carl, days_ago(2))

    assert summary(client, jane, days=14).json()["adoption"] is None
    data = summary(client, boss, days=14).json()
    adoption = data["adoption"]
    assert (adoption["active_users"], adoption["returning_users"], adoption["new_users"]) == (
        3,
        1,
        1,
    )
    assert data["active_users"] == 3

    # every Monday week touching the range, zeros included; only days in the range count
    first = today() - timedelta(days=13)
    asks = {
        "jane": today(),
        "bob": today() - timedelta(days=3),
        "carl": today() - timedelta(days=2),
    }
    expected, week = [], first - timedelta(days=first.weekday())
    while week <= today():
        users = sum(week <= day < week + timedelta(days=7) for day in asks.values())
        expected.append({"week_start": str(week), "users": users})
        week += timedelta(days=7)
    assert adoption["weekly"] == expected
    assert all(date.fromisoformat(w["week_start"]).weekday() == 0 for w in adoption["weekly"])
    assert len(adoption["weekly"]) in (2, 3)


# conversation depth


def test_conversation_depth_counts_in_range_questions_and_buckets_time(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    bob = login(client, sql, "bob@example.com")

    def chat(headers, *ms):
        """A chat with one question per usage_ms value given, each reply taking that long."""
        conversation = uuid.uuid4()
        for n in range(len(ms)):
            ask(client, headers, f"Question {n}", conversation)
        set_usage(sql, conversation, *ms)
        return conversation

    # the bucket edges: under a minute is short, exactly 1 and exactly 10 minutes are medium,
    # anything over 10 minutes is long
    chat(jane, 59_999)  # single, short
    chat(jane, 60_000)  # single, medium
    chat(jane, 300_000, 300_000)  # multi, 600000 ms summed: medium
    chat(jane, 600_001)  # single, long
    # straddles the range start: the first question and its reply are before it, so only two
    # questions and 200000 ms count (all of it would be three questions and long)
    straddle = chat(jane, 500_000, 100_000, 100_000)
    sql(
        "UPDATE chat_messages SET created_at = :t WHERE id IN"
        " (SELECT id FROM chat_messages WHERE conversation_id = :c ORDER BY id LIMIT 2)",
        t=days_ago(10),
        c=straddle,
    )
    # asked before the range, answered inside it: questions are dated by their reply (as in
    # requests and the daily chart), so it counts as a single, long chat in the range
    late = chat(jane, 900_000)
    move(sql, late, days_ago(10), role="user")
    # entirely before the range
    move(sql, chat(jane, 1_000), days_ago(10))
    chat(bob, 0)  # someone else's: admins only

    assert summary(client, jane, days=7).json()["depth"] == {
        "conversations": 6,
        "single_turn": 4,
        "multi_turn": 2,
        "avg_questions": 1.33,  # 8 questions over 6 chats, rounded
        "short": 1,
        "medium": 3,
        "long": 2,
    }
    assert summary(client, boss, days=7).json()["depth"] == {
        "conversations": 7,
        "single_turn": 5,
        "multi_turn": 2,
        "avg_questions": 1.29,  # 9 over 7, rounded
        "short": 2,
        "medium": 3,
        "long": 2,
    }
    # 30 days take in the whole straddling chat (now long), the late question and the old chat:
    # 10 questions over 7 chats
    month = summary(client, jane, days=30).json()["depth"]
    assert (month["conversations"], month["single_turn"], month["multi_turn"]) == (7, 5, 2)
    assert month["avg_questions"] == 1.43
    assert (month["short"], month["medium"], month["long"]) == (2, 2, 3)


def test_a_stopped_question_does_not_make_a_chat_multi_turn(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    chat = uuid.uuid4()
    ask(client, jane, "Why clay?", chat)
    says(reply, "Half", end=None)
    ask(client, jane, "Stopped", chat)
    # a chat whose only question was stopped has no requests, so it isn't a conversation
    says(reply, "Half", end=None)
    ask(client, jane, "Stopped too", uuid.uuid4())
    data = summary(client, jane).json()
    assert data["requests"] == 1
    depth = data["depth"]
    assert (depth["conversations"], depth["single_turn"], depth["multi_turn"]) == (1, 1, 0)
    assert depth["avg_questions"] == 1.0


# nothing at all


def test_an_empty_account_gets_zeros_nulls_and_empty_lists(client, sql) -> None:
    carl = login(client, sql, "carl@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    first = today() - timedelta(days=29)

    data = summary(client, carl).json()
    assert data["outcomes"] == ZERO_OUTCOMES
    assert data["active_users"] == 0
    assert data["previous"] == {
        "from": str(first - timedelta(days=30)),
        "to": str(first - timedelta(days=1)),
        "conversations": 0,
        "requests": 0,
        "answered": 0,
        "answered_rate": None,
        "usage_ms": 0,
        "used_personas": 0,
        "active_users": 0,
    }
    assert data["daily"] == [
        {
            "day": str(first + timedelta(days=n)),
            "conversations": 0,
            "questions": 0,
            "answered": 0,
            "unanswered": 0,
        }
        for n in range(30)
    ]
    assert data["gaps"] == {
        "unanswered_total": 0,
        "unanswered": [],
        "interview_gaps_total": 0,
        "interview_gaps": [],
    }
    assert data["citations"] == {
        "answers_with_citations": 0,
        "cited": [],
        "sources": 0,
        "sources_cited": 0,
        "never_cited": [],
    }
    assert data["pilot"] == {
        "interviews_measured": 0,
        "avg_interview_minutes": None,
        "drafts_measured": 0,
        "median_hours_to_draft": None,
        "topics_summarized": 0,
        "topics_fully_captured": 0,
        "published_personas": 0,
        "working_personas": 0,
    }
    assert data["adoption"] is None
    assert data["review"] == {
        "draft": 0,
        "in_review": 0,
        "approved": 0,
        "rejected": 0,
        "published": 0,
        "avg_review_hours": None,
        "reviews_measured": 0,
    }
    assert data["response_times"] == {"replies_measured": 0, "median_ms": None, "p95_ms": None}
    assert data["retained"] == {"answers": 0, "personas": 0, "people": []}
    assert data["depth"] == ZERO_DEPTH
    assert summary(client, boss).json()["depth"] == ZERO_DEPTH

    # an admin of an empty platform gets an adoption panel of zero weeks
    adoption = summary(client, boss).json()["adoption"]
    assert (adoption["active_users"], adoption["returning_users"], adoption["new_users"]) == (
        0,
        0,
        0,
    )
    assert adoption["weekly"] and all(w["users"] == 0 for w in adoption["weekly"])
