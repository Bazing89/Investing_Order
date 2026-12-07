"""Headline totals for any period, how replies ended, and the day-by-day activity chart.

totals() is what the tiles at the top of the page show. It runs once for the selected range and
once for the equally long period just before it, so every tile can show its change. Every query
joins the message to its conversation, because that's where the owner is (turn_scope)."""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import ColumnElement, Date, and_, cast, distinct, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChatConversation, ChatMessageRow
from app.schemas import (
    Adoption,
    AnswerOutcomes,
    ConversationDepth,
    DailyActivity,
    ResponseTimes,
    WeeklyUsers,
)
from app.services.ChatStorage.status import CANCELLED, COMPLETE, ERROR, NO_ANSWER

Message, Chat = ChatMessageRow, ChatConversation
# assistant rows carry the reply's status and usage; user rows are the questions
REPLY = Message.role == "assistant"
QUESTION = Message.role == "user"


def window(first: date, last: date) -> tuple[datetime, datetime]:
    """The half-open UTC range [first 00:00, the day after last 00:00), as aware datetimes so
    the database session's time zone can't shift it."""
    return (
        datetime.combine(first, time(), UTC),
        datetime.combine(last + timedelta(days=1), time(), UTC),
    )


def scoped(scope: ColumnElement[bool], start: datetime, end: datetime) -> ColumnElement[bool]:
    return and_(Message.created_at >= start, Message.created_at < end, scope)


def messages(*columns):
    """Messages joined to their conversation, so a query can apply the owner scope."""
    return select(*columns).select_from(Message).join(Chat, Chat.id == Message.conversation_id)


async def totals(db: AsyncSession, scope: ColumnElement[bool], start: datetime, end: datetime):
    """(conversations, requests, answered, usage_ms, used_personas, active_users) for the range.
    Stopped replies aren't requests, so they can't drag the answered rate down; errors and
    no-answers are requests that weren't answered."""
    row = (
        await db.execute(
            messages(
                func.count(distinct(Message.conversation_id)),
                func.count().filter(REPLY, Message.status != CANCELLED),
                func.count().filter(REPLY, Message.status == COMPLETE),
                # usage is stored on assistant rows; an empty range reports zero time
                func.coalesce(func.sum(Message.usage_ms), 0),
                func.count(distinct(Chat.persona_id)),
                func.count(distinct(Chat.user_id)).filter(QUESTION),
            ).where(scoped(scope, start, end))
        )
    ).one()
    return tuple(row)


async def outcomes(db: AsyncSession, scope: ColumnElement[bool], start: datetime, end: datetime):
    """How every reply in the range ended. A reply still streaming has no row yet, so it isn't
    counted anywhere."""
    status = Message.status
    answered, no_answer, error, cancelled = (
        await db.execute(
            messages(
                func.count().filter(status == COMPLETE),
                func.count().filter(status == NO_ANSWER),
                func.count().filter(status == ERROR),
                func.count().filter(status == CANCELLED),
            ).where(scoped(scope, start, end), REPLY)
        )
    ).one()
    return AnswerOutcomes(answered=answered, no_answer=no_answer, error=error, cancelled=cancelled)


async def daily(db: AsyncSession, scope: ColumnElement[bool], first: date, last: date):
    """One row per UTC day from first to last, zeros included, so the chart has no gaps. The
    questions summed over the range equal the requests tile."""
    start, end = window(first, last)
    # the UTC calendar day a message was saved on
    day = cast(func.timezone("UTC", Message.created_at), Date).label("day")
    counts = (
        messages(
            day,
            func.count(distinct(Message.conversation_id)).label("conversations"),
            # questions are requests, as in totals(): replies that weren't stopped, dated by the
            # reply, so each day's questions are exactly its answered plus unanswered
            func.count().filter(REPLY, Message.status != CANCELLED).label("questions"),
            func.count().filter(REPLY, Message.status == COMPLETE).label("answered"),
            func.count().filter(REPLY, Message.status.in_([NO_ANSWER, ERROR])).label("unanswered"),
        )
        .where(scoped(scope, start, end))
        .group_by(day)
        .subquery()
    )
    days = select(
        cast(func.generate_series(literal(first), literal(last), timedelta(days=1)), Date).label(
            "day"
        )
    ).subquery()
    rows = (
        await db.execute(
            select(
                days.c.day,
                func.coalesce(counts.c.conversations, 0),
                func.coalesce(counts.c.questions, 0),
                func.coalesce(counts.c.answered, 0),
                func.coalesce(counts.c.unanswered, 0),
            )
            .select_from(days)
            .outerjoin(counts, counts.c.day == days.c.day)
            .order_by(days.c.day)
        )
    ).all()
    return [
        DailyActivity(day=day, conversations=n, questions=asked, answered=done, unanswered=missed)
        for day, n, asked, done, missed in rows
    ]


async def response_times(
    db: AsyncSession, scope: ColumnElement[bool], start: datetime, end: datetime
):
    """Median and 95th percentile of duration_ms over answered replies. No-answer replies never
    call the model, so they'd make the platform look faster than it is; errors and stopped
    replies didn't finish."""
    duration = Message.duration_ms
    measured, median, p95 = (
        await db.execute(
            messages(
                func.count(),
                func.percentile_cont(0.5).within_group(duration),
                func.percentile_cont(0.95).within_group(duration),
            ).where(
                scoped(scope, start, end),
                REPLY,
                Message.status == COMPLETE,
                duration.is_not(None),
                duration >= 0,
            )
        )
    ).one()
    return ResponseTimes(
        replies_measured=measured,
        median_ms=round(median) if median is not None else None,
        p95_ms=round(p95) if p95 is not None else None,
    )


# conversation length buckets, by the replies' summed usage_ms: short is under a minute, long
# is over ten, and both edges (exactly 1 or 10 minutes) count as medium
ONE_MINUTE_MS = 60_000
TEN_MINUTES_MS = 600_000


async def depth(db: AsyncSession, scope: ColumnElement[bool], start: datetime, end: datetime):
    """Single vs multi-turn chats and how long they ran, over chats with a question in the
    range. Only the questions and replies inside the range count, so a chat that began before
    it is measured by its in-range part. A question is a reply that wasn't stopped, the same
    as requests and the daily chart, so a stopped question doesn't make a chat multi-turn."""
    per_chat = (
        messages(
            func.count().filter(REPLY, Message.status != CANCELLED).label("questions"),
            func.coalesce(func.sum(Message.usage_ms).filter(REPLY), 0).label("ms"),
        )
        .where(scoped(scope, start, end))
        .group_by(Message.conversation_id)
        .subquery()
    )
    asked, ms = per_chat.c.questions, per_chat.c.ms
    chats, single, multi, total, short, medium, long = (
        await db.execute(
            select(
                func.count(),
                func.count().filter(asked == 1),
                func.count().filter(asked >= 2),
                func.coalesce(func.sum(asked), 0),
                func.count().filter(ms < ONE_MINUTE_MS),
                func.count().filter(ms >= ONE_MINUTE_MS, ms <= TEN_MINUTES_MS),
                func.count().filter(ms > TEN_MINUTES_MS),
            ).where(asked >= 1)
        )
    ).one()
    return ConversationDepth(
        conversations=chats,
        single_turn=single,
        multi_turn=multi,
        avg_questions=round(total / chats, 2) if chats else None,
        short=short,
        medium=medium,
        long=long,
    )


async def adoption(db: AsyncSession, first: date, last: date, previous: tuple[datetime, datetime]):
    """Who's using it, for admins (every user is in scope). A user is active on a day they sent
    a question. Returning users were also active in the previous period; new users sent their
    first question ever in the range."""
    start, end = window(first, last)
    asker = Chat.user_id

    def active(range_start: datetime, range_end: datetime):
        return (
            messages(asker)
            .where(QUESTION, Message.created_at >= range_start, Message.created_at < range_end)
            .distinct()
        )

    now = active(start, end).subquery()
    before = active(*previous).subquery()
    first_asked = (
        messages(asker, func.min(Message.created_at).label("first"))
        .where(QUESTION)
        .group_by(asker)
        .subquery()
    )
    active_users, returning, new = (
        await db.execute(
            select(
                select(func.count()).select_from(now).scalar_subquery(),
                select(func.count())
                .select_from(now)
                .join(before, before.c.user_id == now.c.user_id)
                .scalar_subquery(),
                select(func.count())
                .select_from(first_asked)
                .where(first_asked.c.first >= start, first_asked.c.first < end)
                .scalar_subquery(),
            )
        )
    ).one()

    # weeks start on Monday (date_trunc('week')), every week touching the range, zeros included
    week = cast(func.date_trunc("week", func.timezone("UTC", Message.created_at)), Date)
    per_week = (
        messages(week.label("week"), func.count(distinct(asker)).label("users"))
        .where(QUESTION, Message.created_at >= start, Message.created_at < end)
        .group_by(week)
        .subquery()
    )
    first_week = cast(func.date_trunc("week", literal(first)), Date)
    weeks = select(
        cast(func.generate_series(first_week, literal(last), timedelta(days=7)), Date).label("week")
    ).subquery()
    rows = (
        await db.execute(
            select(weeks.c.week, func.coalesce(per_week.c.users, 0))
            .select_from(weeks)
            .outerjoin(per_week, per_week.c.week == weeks.c.week)
            .order_by(weeks.c.week)
        )
    ).all()
    return Adoption(
        active_users=active_users,
        returning_users=returning,
        new_users=new,
        weekly=[WeeklyUsers(week_start=week, users=n) for week, n in rows],
    )
