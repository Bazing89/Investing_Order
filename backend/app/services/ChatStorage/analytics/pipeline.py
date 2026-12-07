"""How knowledge moves from an interview into a persona people use: the "Pilot Success Measures",
the "Persona Review Pipeline" and the answers that came from colleagues who have left.

Admins see everything. Everyone else sees their own interviews, the personas they own or
contribute to (review pipeline), the published personas they can see, and their own chats."""

from datetime import datetime

from sqlalchemy import ColumnElement, and_, distinct, exists, extract, func, or_, select, true
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    ChatConversation,
    ChatMessageRow,
    Employee,
    Interview,
    Persona,
    PersonaContributor,
    PersonaReviewStatus,
    PersonaRevision,
    User,
)
from app.schemas import PilotMeasures, RetainedKnowledge, ReviewFunnel
from app.services.ChatStorage.status import COMPLETE
from app.services.persona_access import persona_visible_to
from app.services.roles import is_admin

Message, Chat = ChatMessageRow, ChatConversation
# how many departed colleagues the callout names
PEOPLE = 3


def own_interviews(user: User) -> ColumnElement[bool]:
    return true() if is_admin(user) else Interview.user_id == user.user_id


def manages(user: User) -> ColumnElement[bool]:
    """The personas whose review pipeline the viewer sees: all for an admin, otherwise the ones
    they own or are a contributor to."""
    if is_admin(user):
        return true()
    contributor = exists().where(
        PersonaContributor.persona_id == Persona.id,
        PersonaContributor.employee_id == Employee.id,
        Employee.user_id == user.user_id,
    )
    return or_(Persona.owner_id == user.user_id, contributor)


def answered_in(scope: ColumnElement[bool], start: datetime, end: datetime):
    """Answered replies in the range, in the viewer's chats."""
    return (
        select(Message.id, Chat.persona_id, Message.created_at.label("at"))
        .select_from(Message)
        .join(Chat, Chat.id == Message.conversation_id)
        .where(
            scope,
            Message.role == "assistant",
            Message.status == COMPLETE,
            Message.created_at >= start,
            Message.created_at < end,
        )
    )


def hours(later, earlier):
    return extract("epoch", later - earlier) / 3600.0


async def pilot(
    db: AsyncSession, user: User, scope: ColumnElement[bool], start: datetime, end: datetime
):
    mine = own_interviews(user)

    # active interview time (pauses excluded) of interviews that ended in the range
    interviews_measured, avg_ms = (
        await db.execute(
            select(func.count(), func.avg(Interview.elapsed_ms)).where(
                mine,
                Interview.ended_at >= start,
                Interview.ended_at < end,
                Interview.elapsed_ms > 0,
            )
        )
    ).one()

    # hours from confirming an interview to the first persona version written after it. a role
    # persona can already have versions from earlier interviews, so only later ones count
    first_draft = (
        select(func.min(PersonaRevision.created_at))
        .where(
            PersonaRevision.persona_id == Interview.persona_id,
            PersonaRevision.created_at >= Interview.confirmed_at,
        )
        .correlate(Interview)
        .scalar_subquery()
    )
    drafted = (
        select(hours(first_draft, Interview.confirmed_at).label("hours"))
        .where(
            mine,
            Interview.persona_id.is_not(None),
            Interview.confirmed_at >= start,
            Interview.confirmed_at < end,
            first_draft.is_not(None),
        )
        .subquery()
    )
    drafts_measured, median_hours = (
        await db.execute(
            select(
                func.count(), func.percentile_cont(0.5).within_group(drafted.c.hours)
            ).select_from(drafted)
        )
    ).one()

    # topics the interviewer summarized, and how many it marked with nothing missing
    topic = func.jsonb_array_elements(Interview.summary).table_valued("value").alias("topic")
    gaps = topic.c.value.op("->")("gaps")
    # nothing missing means no gaps key, or an empty list. gaps in any other shape ("none") is
    # unknown, so it isn't counted as fully captured
    no_gaps = or_(
        gaps.is_(None),
        and_(func.jsonb_typeof(gaps) == "array", func.jsonb_array_length(gaps) == 0),
    )
    ended = func.coalesce(Interview.ended_at, Interview.updated_at)
    topics_summarized, fully_captured = (
        await db.execute(
            select(func.count(), func.count().filter(no_gaps))
            .select_from(Interview)
            .join(topic, true())
            .where(
                mine,
                Interview.summary.is_not(None),
                func.jsonb_typeof(Interview.summary) == "array",
                # a stray string or null in the list isn't a topic
                func.jsonb_typeof(topic.c.value) == "object",
                ended >= start,
                ended < end,
            )
        )
    ).one()

    # published personas in scope, and how many answered at least one question in the range
    answered = answered_in(scope, start, end).subquery()
    published, working = (
        await db.execute(
            select(
                func.count(distinct(Persona.id)),
                func.count(distinct(Persona.id)).filter(
                    exists().where(answered.c.persona_id == Persona.id)
                ),
            ).where(
                Persona.published_at.is_not(None),
                # a paused persona answers no one, so it isn't counted as live
                Persona.paused_at.is_(None),
                persona_visible_to(user),
            )
        )
    ).one()

    return PilotMeasures(
        interviews_measured=interviews_measured,
        avg_interview_minutes=round(float(avg_ms) / 60000, 1) if avg_ms is not None else None,
        drafts_measured=drafts_measured,
        median_hours_to_draft=round(float(median_hours), 2) if median_hours is not None else None,
        topics_summarized=topics_summarized,
        topics_fully_captured=fully_captured,
        published_personas=published,
        working_personas=working,
    )


async def review_funnel(db: AsyncSession, user: User, start: datetime, end: datetime):
    """Each persona once, by its latest version's status; published counted separately (a
    published persona's latest version is usually approved, or a newer draft)."""
    in_scope = manages(user)
    latest = (
        select(Persona.id.label("persona_id"), PersonaRevision.status)
        .join(PersonaRevision, PersonaRevision.persona_id == Persona.id)
        .where(in_scope)
        .ext(distinct_on(Persona.id))
        .order_by(Persona.id, PersonaRevision.number.desc())
        .subquery()
    )
    status = latest.c.status
    draft, in_review, approved, rejected = (
        await db.execute(
            select(
                func.count().filter(status == PersonaReviewStatus.DRAFT),
                func.count().filter(status == PersonaReviewStatus.IN_REVIEW),
                func.count().filter(status == PersonaReviewStatus.APPROVED),
                func.count().filter(status == PersonaReviewStatus.REJECTED),
            ).select_from(latest)
        )
    ).one()
    published = (
        await db.execute(select(func.count()).where(in_scope, Persona.published_at.is_not(None)))
    ).scalar_one()
    reviews_measured, avg_hours = (
        await db.execute(
            select(
                func.count(),
                func.avg(hours(PersonaRevision.reviewed_at, PersonaRevision.submitted_at)),
            )
            .join(Persona, Persona.id == PersonaRevision.persona_id)
            .where(
                in_scope,
                PersonaRevision.submitted_at.is_not(None),
                PersonaRevision.reviewed_at >= start,
                PersonaRevision.reviewed_at < end,
                # an import approves itself the moment it's made, that isn't a review
                PersonaRevision.reviewed_at > PersonaRevision.submitted_at,
            )
        )
    ).one()
    return ReviewFunnel(
        draft=draft,
        in_review=in_review,
        approved=approved,
        rejected=rejected,
        published=published,
        avg_review_hours=round(float(avg_hours), 2) if avg_hours is not None else None,
        reviews_measured=reviews_measured,
    )


async def retained(
    db: AsyncSession, user: User, scope: ColumnElement[bool], start: datetime, end: datetime
):
    """Answered replies in the viewer's chats from personas with a contributor whose login had
    already left the company when the answer came. Only personas the viewer can see are named
    or counted."""
    departed = (
        select(PersonaContributor.persona_id, Employee.full_name, User.left_at)
        .join(Employee, Employee.id == PersonaContributor.employee_id)
        .join(User, User.user_id == Employee.user_id)
        .where(User.left_at.is_not(None))
        .subquery()
    )
    answered = answered_in(scope, start, end).subquery()
    # an answer from before they left was still them, not knowledge kept after they went
    after_leaving = and_(
        departed.c.persona_id == answered.c.persona_id, answered.c.at >= departed.c.left_at
    )
    from_departed = (
        select(answered.c.id, answered.c.persona_id, answered.c.at)
        .join(Persona, Persona.id == answered.c.persona_id)
        .where(persona_visible_to(user), exists().where(after_leaving))
        .subquery()
    )
    answers, personas = (
        await db.execute(
            select(func.count(), func.count(distinct(from_departed.c.persona_id))).select_from(
                from_departed
            )
        )
    ).one()
    people = []
    if answers:
        people = list(
            (
                await db.execute(
                    # only the people who had left before one of those answers
                    select(departed.c.full_name)
                    .join(
                        from_departed,
                        and_(
                            from_departed.c.persona_id == departed.c.persona_id,
                            from_departed.c.at >= departed.c.left_at,
                        ),
                    )
                    .distinct()
                    .order_by(departed.c.full_name)
                    .limit(PEOPLE)
                )
            ).scalars()
        )
    return RetainedKnowledge(answers=answers, personas=personas, people=people)
