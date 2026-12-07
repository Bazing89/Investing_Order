"""Odd saved data must never break the analytics summary: one bad row would 500 the whole page."""

import json
import uuid

from tests.test_analytics import summary
from tests.test_analytics_insights import add_doc, add_interview, says, source
from tests.test_chats import ask, user_id
from tests.test_documents import login


def test_citations_survive_odd_document_ids(client, sql, reply) -> None:
    jane = login(client, sql, "jane@example.com")
    alpha, bravo, delta = add_doc(sql, "Alpha"), add_doc(sql, "Bravo"), add_doc(sql, "Delta")
    says(reply, "Piles [1], clay [2], silt [3], sand [4].", [source(1, alpha), source(2, bravo)])
    chat = uuid.uuid4()
    ask(client, jane, "Why piles?", chat)
    # older or hand-edited rows: document_ids null, a string, empty, and a source that isn't
    # even an object. each falls back to its document_id (or is skipped), never a 500
    odd = [
        {"rank": 1, "document_id": alpha, "document_ids": None},
        {"rank": 2, "document_id": bravo, "document_ids": "7"},
        {"rank": 3, "document_id": delta, "document_ids": []},
        "not a source",
        # digits too big for a bigint: skipped, not cast (the cast would fail the page)
        {"rank": 4, "document_id": 99999999999999999999, "document_ids": ["9" * 30]},
    ]
    sql(
        "UPDATE chat_messages SET sources = CAST(:s AS jsonb)"
        " WHERE conversation_id = :c AND role = 'assistant'",
        s=json.dumps(odd),
        c=chat,
    )
    response = client.get("/api/analytics/chat/summary?days=30", headers=jane)
    assert response.status_code == 200
    cited = {row["title"]: row["answers"] for row in response.json()["citations"]["cited"]}
    assert cited == {"Alpha": 1, "Bravo": 1, "Delta": 1}


def test_interview_summaries_in_odd_shapes_are_skipped(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    owner = user_id(sql, "jane@example.com")
    add_interview(sql, owner, summary=[{"topic": "Soil", "gaps": ["Clay limits", "Pile depth"]}])
    add_interview(sql, owner, summary=[None, 3, "loose", {"topic": "Odd", "gaps": {"a": 1}}])
    add_interview(sql, owner, summary={"topic": "Not a list"})
    data = summary(client, jane).json()
    # gaps listed in the order the summary has them
    assert [g["gap"] for g in data["gaps"]["interview_gaps"]] == ["Clay limits", "Pile depth"]
    assert data["pilot"]["topics_summarized"] == 2
    assert data["pilot"]["topics_fully_captured"] == 0


def test_the_interview_gap_sample_covers_topics_before_repeating_one(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    owner = user_id(sql, "jane@example.com")
    topics = [
        {"topic": "Soil", "gaps": ["Soil 1", "Soil 2", "Soil 3"]},
        {"topic": "Water", "gaps": ["Water 1", "Water 2"]},
    ]
    add_interview(sql, owner, summary=topics)
    gaps = summary(client, jane).json()["gaps"]
    assert gaps["interview_gaps_total"] == 5
    order = ["Soil 1", "Water 1", "Soil 2", "Water 2", "Soil 3"]
    assert [g["gap"] for g in gaps["interview_gaps"]] == order
