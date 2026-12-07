"""The "Knowledge Gaps" panel: what people asked that no persona could answer, and what the AI
interviewer flagged as still missing, so the next interview knows what to ask.

An unanswered question is the question right before a "no answer" reply in the same chat (the
search found nothing relevant, so the model was never asked). Errors aren't gaps: the knowledge
may well be there. Questions are grouped like the "Common questions" panel."""

from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, Text, cast, distinct, func, select, true
from sqlalchemy.dialects.postgresql import aggregate_order_by, distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChatConversation, ChatMessageRow, Employee, Interview, Persona, User
from app.schemas import InterviewGap, KnowledgeGaps, UnansweredQuestion
from app.services.ChatStorage.analytics.questions import MIN_WORDS, normalized
from app.services.ChatStorage.status import NO_ANSWER
from app.services.persona_access import visible_kind, visible_name
from app.services.roles import is_admin

Message, Chat = ChatMessageRow, ChatConversation
# how many of each the panel lists
TOP = 5
# the interview gaps listed (the most recent interviews first)
SAMPLE = 6


async def unanswered(
    db: AsyncSession, user: User, scope: ColumnElement[bool], start: datetime, end: datetime
):
    """(how many different questions got no answer in the range, the most asked of them)."""
    order = (Message.conversation_id, Message.id)
    # every message next to the one before it in its chat. a question and its reply are saved
    # together, so a day of slack before the range is plenty to pair a question asked just
    # before midnight, without windowing over every message ever stored
    paired = (
        select(
            Message.id,
            Message.role,
            Message.status,
            Message.created_at,
            Chat.persona_id,
            func.lag(Message.role)
            .over(partition_by=Message.conversation_id, order_by=order)
            .label("asked_role"),
            func.lag(Message.content)
            .over(partition_by=Message.conversation_id, order_by=order)
            .label("asked"),
        )
        .select_from(Message)
        .join(Chat, Chat.id == Message.conversation_id)
        .where(scope, Message.created_at >= start - timedelta(days=1), Message.created_at < end)
        .subquery()
    )
    missed = (
        select(
            paired.c.id,
            paired.c.created_at,
            paired.c.persona_id,
            paired.c.asked,
            normalized(paired.c.asked).label("key"),
        )
        .where(
            paired.c.role == "assistant",
            paired.c.status == NO_ANSWER,
            paired.c.asked_role == "user",
            paired.c.created_at >= start,
            paired.c.created_at < end,
        )
        .subquery()
    )
    # "hi" or "thanks" getting no answer isn't missing knowledge
    words = func.cardinality(func.regexp_split_to_array(missed.c.key, " "))
    missed = select(missed).where(missed.c.key != "", words >= MIN_WORDS).subquery()
    # different questions, so it matches the list (one row per question) in "Showing 5 of N"
    total = (await db.execute(select(func.count(distinct(missed.c.key))))).scalar_one()
    if not total:
        return 0, []

    # one row per question, whoever it was asked of, so a question every persona misses
    # ranks by all of its misses instead of being split into one small row per persona
    asks = func.count().label("asks")
    last = func.max(missed.c.created_at).label("last")
    # the wording the most recent asker used stands in for the group
    latest = func.array_agg(
        aggregate_order_by(missed.c.asked, missed.c.created_at.desc(), missed.c.id.desc())
    )[1].label("question")
    top = (
        select(missed.c.key, latest, asks, last)
        .group_by(missed.c.key)
        .order_by(asks.desc(), last.desc(), missed.c.key)
        .limit(TOP)
        .subquery()
    )
    # the persona each one was missed by most (the latest miss breaks a tie)
    per_persona = (
        select(
            missed.c.key,
            missed.c.persona_id,
            func.count().label("misses"),
            func.max(missed.c.created_at).label("at"),
        )
        .group_by(missed.c.key, missed.c.persona_id)
        .subquery()
    )
    most = (
        select(per_persona.c.key, per_persona.c.persona_id)
        .ext(distinct_on(per_persona.c.key))
        .order_by(per_persona.c.key, per_persona.c.misses.desc(), per_persona.c.at.desc())
        .subquery()
    )
    rows = (
        await db.execute(
            select(
                top.c.question,
                top.c.asks,
                most.c.persona_id,
                visible_name(user, most.c.persona_id),
                visible_kind(user),
                top.c.last,
            )
            .select_from(top)
            .join(most, most.c.key == top.c.key)
            .outerjoin(Persona, Persona.id == most.c.persona_id)
            .order_by(top.c.asks.desc(), top.c.last.desc(), top.c.key)
        )
    ).all()
    return total, [
        UnansweredQuestion(
            question=question,
            asks=n,
            persona_id=persona_id,
            persona=persona,
            persona_kind=kind,
            last_asked=at,
        )
        for question, n, persona_id, persona, kind, at in rows
    ]


async def flagged(db: AsyncSession, user: User, start: datetime, end: datetime):
    """(gaps flagged in interviews that ended in the range, a sample of the most recent).
    Admins see every interview, everyone else only their own."""
    # with ordinality, so the sample can follow the order the summary has them
    topics = (
        func.jsonb_array_elements(Interview.summary)
        .table_valued("value", with_ordinality="ordinality")
        .alias("topic")
    )
    gaps = (
        func.jsonb_array_elements_text(topics.c.value.op("->")("gaps"))
        .table_valued("value", with_ordinality="ordinality")
        .alias("gap")
    )
    ended = func.coalesce(Interview.ended_at, Interview.updated_at)
    # whose interview it was: the person interviewed, else whoever ran it, else its title
    subject = func.coalesce(
        func.nullif(func.btrim(Employee.full_name), ""),
        func.nullif(func.btrim(User.name), ""),
        func.nullif(func.btrim(Interview.subject), ""),
        "Interview",
    )
    query = (
        select(
            Interview.interview_id,
            subject,
            cast(topics.c.value.op("->>")("topic"), Text),
            gaps.c.value,
        )
        .select_from(Interview)
        .outerjoin(Employee, Employee.id == Interview.employee_id)
        .outerjoin(User, User.user_id == Interview.user_id)
        .join(topics, true())
        .join(gaps, true())
        .where(
            Interview.summary.is_not(None),
            func.jsonb_typeof(Interview.summary) == "array",
            # a topic's gaps must be a list, or jsonb_array_elements_text fails the whole query
            func.jsonb_typeof(topics.c.value.op("->")("gaps")) == "array",
            func.btrim(gaps.c.value) != "",
            ended >= start,
            ended < end,
            true() if is_admin(user) else Interview.user_id == user.user_id,
        )
    )
    counted = query.subquery()
    total = (await db.execute(select(func.count()).select_from(counted))).scalar_one()
    # each topic's first gap before anyone's second, so the sample covers several topics (and
    # interviews) instead of six lines about one topic. newest interviews first, then the
    # order the summary has them
    rows = (
        await db.execute(
            query.order_by(
                gaps.c.ordinality,
                ended.desc(),
                Interview.interview_id,
                topics.c.ordinality,
            ).limit(SAMPLE)
        )
    ).all()
    return total, [
        InterviewGap(interview_id=interview, subject=who, topic=topic or "Interview", gap=gap)
        for interview, who, topic, gap in rows
    ]


async def knowledge_gaps(
    db: AsyncSession, user: User, scope: ColumnElement[bool], start: datetime, end: datetime
):
    unanswered_total, questions = await unanswered(db, user, scope, start, end)
    interview_total, interview_gaps = await flagged(db, user, start, end)
    return KnowledgeGaps(
        unanswered_total=unanswered_total,
        unanswered=questions,
        interview_gaps_total=interview_total,
        interview_gaps=interview_gaps,
    )
