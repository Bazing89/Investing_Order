"""Everything the analytics page shows, read from the stored chats (chat_conversations and
chat_messages) with SQLAlchemy. There are no separate analytics tables: a chat counts as
long as it is saved, and deleting a chat removes it from these numbers too."""

from datetime import date, timedelta

from sqlalchemy import and_, any_, distinct, func, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChatConversation, ChatMessageRow, Document, Employee, Persona, User
from app.schemas import ChatAnalytics, PeriodTotals, PersonaUsage, PersonaUserUsage, TopicCount
from app.services.ChatStorage.analytics import (
    citations,
    gaps,
    interviews,
    pipeline,
    questions,
    trends,
)
from app.services.ChatStorage.status import CANCELLED, COMPLETE, ERROR
from app.services.document_access import visible_to
from app.services.persona_access import visible_kind, visible_name
from app.services.roles import is_admin

Message, Chat = ChatMessageRow, ChatConversation
# Reuse this aggregate across panels: multiple turns still represent one chat.
conversations = func.count(distinct(Message.conversation_id)).label("conversations")


def turn_scope(user: User):
    """Admins see everyone's usage, everyone else only their own."""
    return true() if is_admin(user) else Chat.user_id == user.user_id


async def summary(db: AsyncSession, user: User, start: date, last: date):
    """Aggregate saved turns from start to last, both UTC calendar days included."""
    days = (last - start).days + 1
    # half-open UTC range [start 00:00, the day after last 00:00), aware datetimes so the
    # session time zone can't shift it
    window = trends.window(start, last)
    # the equally long period just before, for each tile's change
    before_first, before_last = start - timedelta(days=days), start - timedelta(days=1)
    before = trends.window(before_first, before_last)
    scope = turn_scope(user)
    in_range = and_(Message.created_at >= window[0], Message.created_at < window[1], scope)
    # assistant rows carry the reply's status, usage and persona
    reply = Message.role == "assistant"

    def messages(*columns):
        """Join messages to their conversation so every query can apply owner scope."""
        return select(*columns).select_from(Message).join(Chat, Chat.id == Message.conversation_id)

    # stopped replies don't count as requests, so they can't drag the answered rate down;
    # errors and no-answer replies remain requests, only complete replies count as answered
    count, requests, answered, usage_ms, used, active = await trends.totals(db, scope, *window)
    p_count, p_requests, p_answered, p_usage, p_used, p_active = await trends.totals(
        db, scope, *before
    )

    # Identity comes from the saved conversation; names are display labels only.
    display_name = visible_name(user)
    persona_usage = func.coalesce(func.sum(Message.usage_ms), 0)
    persona_users = (
        await db.execute(
            messages(
                Chat.persona_id,
                display_name,
                visible_kind(user),
                User.user_id,
                func.coalesce(User.name, User.email),
                conversations,
                # every message, questions and replies, across all of those chats
                func.count(),
                func.count().filter(reply, Message.status != CANCELLED),
                func.count().filter(reply, Message.status == COMPLETE),
                func.count().filter(reply, Message.status == ERROR),
                persona_usage,
                func.max(Message.created_at),
            )
            .join(User, User.user_id == Chat.user_id)
            .join(Persona, Persona.id == Chat.persona_id)
            .where(in_range, Chat.persona_id.is_not(None))
            .group_by(Chat.persona_id, Persona.id, User.user_id)
            .order_by(
                persona_usage.desc(),
                conversations.desc(),
                display_name,
                Chat.persona_id,
                User.email,
            )
        )
    ).all()
    # Retain the existing document-based persona panel for API compatibility. only documents the
    # viewer can still read count, so it never names the person behind one they've lost access to
    personas = (
        await db.execute(
            messages(Employee.id, Employee.full_name, conversations)
            .join(Document, Document.id == any_(Message.document_ids))
            .join(Employee, Employee.id == Document.employee_id)
            .where(in_range, reply, visible_to(user))
            .group_by(Employee.id)
            .order_by(conversations.desc(), Employee.full_name)
            .limit(5)
        )
    ).all()
    topic_count = func.count().label("questions")
    topics = (
        await db.execute(
            messages(Message.topic, conversations, topic_count)
            .where(in_range, Message.role == "user", Message.topic.is_not(None))
            .group_by(Message.topic)
            .order_by(topic_count.desc(), Message.topic)
        )
    ).all()
    return ChatAnalytics(
        from_=start,
        to=last,
        scope="all" if is_admin(user) else "own",
        conversations=count,
        requests=requests,
        answered=answered,
        # No eligible requests means the rate is undefined, rather than a failed-answer rate.
        answered_rate=answered / requests if requests else None,
        usage_ms=usage_ms,
        used_personas=used,
        personas=[
            PersonaUsage(employee_id=employee_id, name=name, conversations=n)
            for employee_id, name, n in personas
        ],
        topics=[
            TopicCount(topic=topic, conversations=n, questions=questions)
            for topic, n, questions in topics
        ],
        questions=await questions.common(db, user, in_range),
        interviews=await interviews.patterns(db, user, *window),
        active_users=active,
        outcomes=await trends.outcomes(db, scope, *window),
        previous=PeriodTotals(
            from_=before_first,
            to=before_last,
            conversations=p_count,
            requests=p_requests,
            answered=p_answered,
            answered_rate=p_answered / p_requests if p_requests else None,
            usage_ms=p_usage,
            used_personas=p_used,
            active_users=p_active,
        ),
        daily=await trends.daily(db, scope, start, last),
        gaps=await gaps.knowledge_gaps(db, user, scope, *window),
        citations=await citations.citations(db, user, scope, *window),
        pilot=await pipeline.pilot(db, user, scope, *window),
        # who else is using it only means something when everyone is in scope
        adoption=await trends.adoption(db, start, last, before) if is_admin(user) else None,
        review=await pipeline.review_funnel(db, user, *window),
        response_times=await trends.response_times(db, scope, *window),
        retained=await pipeline.retained(db, user, scope, *window),
        depth=await trends.depth(db, scope, *window),
        persona_users=[
            PersonaUserUsage(
                persona_id=persona_id,
                persona=persona,
                persona_kind=kind,
                user_id=owner,
                user=owner_name,
                conversations=n,
                messages=sent,
                requests=asked,
                answered=done,
                answered_rate=done / asked if asked else None,
                errors=failed,
                usage_ms=ms,
                last_used=last_used,
            )
            for (
                persona_id,
                persona,
                kind,
                owner,
                owner_name,
                n,
                sent,
                asked,
                done,
                failed,
                ms,
                last_used,
            ) in persona_users
        ],
    )
