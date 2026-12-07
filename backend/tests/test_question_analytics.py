"""The "Common questions" and "Interview answer patterns" parts of the analytics summary."""

import uuid

from tests.test_analytics import summary
from tests.test_chats import ask, user_id
from tests.test_documents import login
from tests.test_personas import add_persona


def test_common_questions_group_near_duplicates_and_stay_in_scope(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    geo = add_persona(sql, "Geotechnical Engineering Guide")

    # the same question three ways: case, punctuation and spacing don't split it
    ask(client, jane, "Why did we pick piles?", uuid.uuid4(), persona_id=geo)
    ask(client, jane, "why did we  pick piles", uuid.uuid4(), persona_id=geo)
    ask(client, jane, "Why did we PICK piles??", uuid.uuid4())
    ask(client, jane, "What about drainage design?", uuid.uuid4(), persona_id=geo)
    ask(client, jane, "Hi", uuid.uuid4())  # too short to rank
    old = uuid.uuid4()
    ask(client, jane, "What about drainage design?", old)
    sql(
        "UPDATE chat_messages SET created_at = now() - interval '40 days' "
        "WHERE conversation_id = :c",
        c=old,
    )
    secret = "Who signs off the stormwater permit?"
    ask(client, boss, secret, uuid.uuid4())
    ask(client, boss, secret, uuid.uuid4())

    own = summary(client, jane).json()["questions"]
    assert [(q["question"], q["asks"], q["conversations"]) for q in own] == [
        # the latest wording stands for the group
        ("Why did we PICK piles??", 3, 3),
        ("What about drainage design?", 1, 1),
    ]
    assert [
        (p["persona_id"], p["persona"], p["persona_kind"], p["asks"]) for p in own[0]["personas"]
    ] == [
        (geo, "Geotechnical Engineering Guide", "team", 2),
        (None, "All documents", None, 1),
    ]
    assert own[0]["last_asked"]
    # a regular user never sees anyone else's questions
    assert secret not in {q["question"] for q in own}

    everyone = summary(client, boss).json()["questions"]
    assert [(q["question"], q["asks"]) for q in everyone] == [
        ("Why did we PICK piles??", 3),
        (secret, 2),
        ("What about drainage design?", 1),
    ]
    # the 90 day range picks up the older ask
    longer = summary(client, jane, days=90).json()["questions"]
    assert ("What about drainage design?", 2) in {(q["question"], q["asks"]) for q in longer}


def test_common_questions_leave_out_starters_and_space_punctuation(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    geo = add_persona(sql, "Geotechnical Engineering Guide")
    starter = "What were the key foundation decisions at Meridian?"
    sql("UPDATE personas SET suggested_questions = :q WHERE id = :p", q=[starter], p=geo)
    # two clicks on the suggested question, then the same words typed differently
    ask(client, jane, starter, uuid.uuid4(), persona_id=geo)
    ask(client, jane, starter, uuid.uuid4(), persona_id=geo)
    ask(client, jane, "what were the key foundation decisions at meridian", uuid.uuid4())
    # a hyphen counts as a space, an apostrophe keeps the word whole
    ask(client, jane, "How is cross-office staffing planned?", uuid.uuid4())
    ask(client, jane, "how is cross office staffing planned", uuid.uuid4())
    ask(client, jane, "We're short on pile-caps", uuid.uuid4())

    rows = {q["question"]: q for q in summary(client, jane).json()["questions"]}
    assert rows["how is cross office staffing planned"]["asks"] == 2
    # only the typed one counts, and it's in a chat with no persona
    typed = rows["what were the key foundation decisions at meridian"]
    assert typed["asks"] == 1 and typed["personas"][0]["persona"] == "All documents"
    assert starter not in rows
    assert rows["We're short on pile-caps"]["asks"] == 1


def test_common_questions_empty_and_capped(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    assert summary(client, jane).json()["questions"] == []
    for n in range(7):
        ask(client, jane, f"Question number {n} please", uuid.uuid4())
    assert len(summary(client, jane).json()["questions"]) == 5


def add_interview(sql, owner, topics, agent=True) -> uuid.UUID:
    interview = uuid.uuid4()
    sql(
        "INSERT INTO interviews (interview_id, user_id, topics) VALUES (:i, :u, :t)",
        i=interview,
        u=owner,
        t=topics,
    )
    if agent:  # the interview agent keeps its LangGraph state in checkpoints
        sql(
            "INSERT INTO checkpoints (thread_id, checkpoint_id, checkpoint) VALUES (:i, '1', '{}')",
            i=str(interview),
        )
    return interview


def add_turn(sql, interview, topic, answer, days_ago=0) -> None:
    sql(
        "INSERT INTO interview_turns (interview_id, question, answer, topic, answered_at) "
        "VALUES (:i, 'Q?', :a, :t, now() - make_interval(days => :d))",
        i=interview,
        a=answer,
        t=topic,
        d=days_ago,
    )


def test_interview_patterns_measure_answers_topics_and_follow_ups(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    boss = login(client, sql, "boss@example.com", role="admin")
    empty = summary(client, jane).json()["interviews"]
    assert empty == {
        "interviews": 0,
        "answers": 0,
        "avg_answer_words": None,
        "topics_covered": 0,
        "topics_followed_up": 0,
        "follow_up_rate": None,
        "topics": [],
    }

    mine = add_interview(sql, user_id(sql, "jane@example.com"), ["Foundations", "Drainage"])
    add_turn(sql, mine, 0, "We used driven piles")  # 4 words
    add_turn(sql, mine, 0, "Because of the soft clay layer")  # 6, a follow-up
    add_turn(sql, mine, 1, "Swales")  # 1
    add_turn(sql, mine, None, "From an old transcript here")  # 5, no topic
    add_turn(sql, mine, None, " . ")  # no words: an answer, but not in the average
    add_turn(sql, mine, 1, "Too old to count", days_ago=40)
    theirs = add_interview(sql, user_id(sql, "boss@example.com"), ["foundations"])
    add_turn(sql, theirs, 0, "Mat foundation")
    # answered through /turns, not the agent: its two answers aren't a follow-up
    manual = add_interview(sql, user_id(sql, "boss@example.com"), ["Drainage"], agent=False)
    add_turn(sql, manual, 0, "Swales again")
    add_turn(sql, manual, 0, "And a pond")

    own = summary(client, jane).json()["interviews"]
    assert (own["interviews"], own["answers"], own["avg_answer_words"]) == (1, 5, 4.0)
    # two topics answered, one of them needed a follow-up
    assert (own["topics_covered"], own["topics_followed_up"], own["follow_up_rate"]) == (2, 1, 0.5)
    assert own["topics"] == [
        {"topic": "Foundations", "interviews": 1, "answers": 2},
        {"topic": "Drainage", "interviews": 1, "answers": 1},
    ]

    everyone = summary(client, boss).json()["interviews"]
    assert (everyone["interviews"], everyone["answers"]) == (3, 8)
    # the /turns interview counts as answers but not toward follow-ups
    assert (everyone["topics_covered"], everyone["topics_followed_up"]) == (3, 1)
    # "Foundations" and "foundations" are one topic. it ties with Drainage on answers and
    # interviews, so ties go alphabetically: Drainage first
    by_name = {t["topic"].lower(): (t["interviews"], t["answers"]) for t in everyone["topics"]}
    assert by_name == {"drainage": (2, 3), "foundations": (2, 3)}
    assert [t["topic"].lower() for t in everyone["topics"]] == ["drainage", "foundations"]
    # the 90 day range includes the old drainage follow-up
    longer = summary(client, jane, days=90).json()["interviews"]
    assert (longer["topics_followed_up"], longer["topics_covered"]) == (2, 2)


def test_common_questions_hide_a_persona_the_asker_cant_see_any_more(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    hidden = add_persona(sql, "Hidden Guide")
    ask(client, jane, "Who reviewed the slope report?", uuid.uuid4(), persona_id=hidden)
    # it's made private after she asked, so its name and its kind are both hidden from her
    sql("UPDATE personas SET visibility = 'private' WHERE id = :p", p=hidden)

    [question] = summary(client, jane).json()["questions"]
    assert question["personas"] == [
        {"persona_id": hidden, "persona": "Unavailable persona", "persona_kind": None, "asks": 1}
    ]
