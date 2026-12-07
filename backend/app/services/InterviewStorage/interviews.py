"""Start, load, continue, complete and delete interviews. Everything async. Writes are owner
only; admins can also list and load anyone's interviews to review them.

Each turn is its own row in interview_turns. Saving one first updates the interview row with
a check that it's still in progress, which also locks it, so a turn can't land after the
interview is completed and turns from two tabs are saved one after the other.
"""

import uuid

from fastapi import HTTPException
from sqlalchemy import column, exists, func, or_, select, table, update
from sqlalchemy import delete as sql_delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models import Employee, Interview, InterviewStatus, InterviewTurnRow, User
from app.schemas import InterviewStart, InterviewTurn
from app.services.contribution_sources import collection_for
from app.services.InterviewStorage.topics import opening
from app.services.roles import is_admin

# LangGraph's checkpointer creates and owns this table, so it's described here (just the
# column we read) rather than as a model, which would add it to the app's metadata
checkpoints = table("checkpoints", column("thread_id"))


def has_agent_state(interview_id: uuid.UUID):
    """Whether the interview agent (LangGraph's checkpointer) has saved state for an interview."""
    return select(exists().where(checkpoints.c.thread_id == str(interview_id)))


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Interview not found")


def _already_completed() -> HTTPException:
    return HTTPException(status_code=409, detail="Interview is already completed")


def _is_owner(user: User, interview_id: uuid.UUID):
    return (Interview.interview_id == interview_id, Interview.user_id == user.user_id)


async def start(
    db: AsyncSession, user: User, employee: Employee, data: InterviewStart
) -> Interview:
    """One unfinished interview at a time: while a user has one in progress, or completed
    but not yet confirmed, starting another returns 409 with its id so the page resumes it.
    Once it's confirmed they can start as many more as they like. employee is the profile
    it captures knowledge from. Locking the user's row makes two starts at once run one
    after the other, so the second one sees the first."""
    await db.execute(select(User.user_id).where(User.user_id == user.user_id).with_for_update())
    query = (
        select(Interview.interview_id, Interview.user_id)
        .where(
            or_(Interview.user_id == user.user_id, Interview.employee_id == employee.id),
            # a confirmed interview is finished and never blocks the next one
            Interview.confirmed_at.is_(None),
        )
        .order_by(
            (Interview.user_id == user.user_id).desc(),
            (Interview.status == InterviewStatus.IN_PROGRESS).desc(),
            Interview.updated_at.desc(),
            Interview.interview_id.desc(),
        )
        .limit(1)
    )
    existing = (await db.execute(query)).first()
    if existing:
        if existing.user_id != user.user_id:
            raise HTTPException(
                status_code=409,
                detail="Your employee profile already has an interview under another account. "
                "Contact an administrator for help.",
            )
        detail = {
            "message": "Finish or confirm your current interview before starting another",
            "interview_id": str(existing.interview_id),
        }
        raise HTTPException(status_code=409, detail=detail)
    interview = Interview(
        user_id=user.user_id,
        employee_id=employee.id,
        subject=data.subject,
        target_persona=data.target_persona,
        role=data.role,
        persona_target=data.persona_target,
        topics=data.topics,
        next_question=opening(data.topics[0]),
        turns=[],
    )
    db.add(interview)
    await db.flush()
    collection = await collection_for(db, user, create=True)
    collection.interview_id = interview.interview_id
    await db.commit()
    return interview


async def own_interview(db: AsyncSession, user: User, interview_id: uuid.UUID) -> Interview:
    """The caller's interview without its turns, or 404 (also for someone else's, so ids
    can't be probed)."""
    interview = await db.get(Interview, interview_id)
    if interview is None or interview.user_id != user.user_id:
        raise _not_found()
    return interview


async def get(
    db: AsyncSession,
    user: User,
    interview_id: uuid.UUID,
    *,
    lock: bool = False,
    admin_can_read: bool = False,
) -> Interview:
    """The caller's interview with its turns, or 404. With admin_can_read, an admin can load
    anyone's (read only: the write paths never pass it)."""
    if admin_can_read and is_admin(user):
        where = (Interview.interview_id == interview_id,)
    else:
        where = _is_owner(user, interview_id)
    query = (
        select(Interview)
        .where(*where)
        .options(selectinload(Interview.turns))
        .execution_options(populate_existing=True)
    )
    interview = await db.scalar(query.with_for_update() if lock else query)
    if interview is None:
        raise _not_found()
    # Existing manual interviews must keep using /turns; switching would omit their
    # saved answers from the agent's checkpoint history. This is response metadata.
    if interview.turns:
        interview.answer_mode = (
            "agent" if await db.scalar(has_agent_state(interview_id)) else "manual"
        )
    else:
        interview.answer_mode = "unstarted" if interview.next_question else "manual"
    return interview


async def list_interviews(
    db: AsyncSession,
    user: User,
    status: InterviewStatus | None = None,
    limit: int = 50,
    *,
    everyone: bool = False,
    offset: int = 0,
) -> list[Interview]:
    """The caller's interviews, most recently active first. everyone=True lists all users'
    interviews, the route only allows it for admins."""
    query = select(Interview)
    if not everyone:
        query = query.where(Interview.user_id == user.user_id)
    if status is not None:
        query = query.where(Interview.status == status)
    query = (
        query.order_by(Interview.updated_at.desc(), Interview.interview_id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(await db.scalars(query))


async def append_turn(
    db: AsyncSession, user: User, interview_id: uuid.UUID, turn: InterviewTurn
) -> Interview:
    """Save one question/answer and optionally move progress."""
    interview = await get(db, user, interview_id, lock=True)
    if interview.status == InterviewStatus.COMPLETED:
        raise _already_completed()
    # topics never change after start, so checking against the loaded row is safe
    if turn.current_topic is not None and turn.current_topic >= len(interview.topics):
        raise HTTPException(status_code=422, detail="current_topic is not one of the topics")

    now = await db.scalar(select(func.now()))
    gap_ms = max(0, int((now - interview.updated_at).total_seconds() * 1000))
    elapsed_ms = interview.elapsed_ms + min(gap_ms, get_settings().chat_idle_minutes * 60000)
    values = {"updated_at": func.now(), "elapsed_ms": elapsed_ms}
    if turn.current_topic is not None:
        values["current_topic"] = turn.current_topic

    # status is checked again here in case it was completed (or deleted) since we read it.
    # the row stays locked until commit, so complete waits for this turn
    topic = await db.scalar(
        update(Interview)
        .where(*_is_owner(user, interview_id), Interview.status == InterviewStatus.IN_PROGRESS)
        .values(**values)
        .returning(Interview.current_topic)
    )
    if topic is None:
        still_there = await db.scalar(
            select(Interview.interview_id).where(*_is_owner(user, interview_id))
        )
        await db.rollback()
        raise _already_completed() if still_there else _not_found()

    # an interview the agent has state for is answered through /answer, so the agent never
    # misses a turn. checked now that the row is locked, so an /answer that got in first counts
    if await db.scalar(has_agent_state(interview_id)):
        await db.rollback()
        raise HTTPException(status_code=409, detail="This interview is answered through /answer")
    db.add(
        InterviewTurnRow(
            interview_id=interview_id,
            question=turn.question,
            answer=turn.answer,
            # the turn belongs to the topic progress is on once it's saved
            topic=topic,
            # a client clock running ahead mustn't break asked_at <= answered_at
            asked_at=func.least(turn.asked_at, func.now()) if turn.asked_at else None,
        )
    )
    await db.commit()
    return await get(db, user, interview_id)


async def complete(db: AsyncSession, user: User, interview_id: uuid.UUID) -> Interview:
    """Mark the interview finished. Completing it again returns it unchanged."""
    interview = await get(db, user, interview_id, lock=True)
    if interview.status != InterviewStatus.COMPLETED:
        await db.execute(
            update(Interview)
            .where(*_is_owner(user, interview_id), Interview.status == InterviewStatus.IN_PROGRESS)
            .values(status=InterviewStatus.COMPLETED, ended_at=func.now(), updated_at=func.now())
        )
        await db.commit()
    # if another request completed or deleted it in between, this returns what it saved or 404s
    return await get(db, user, interview_id)


async def delete(db: AsyncSession, user: User, interview_id: uuid.UUID) -> None:
    """Delete one of the caller's interviews and its turns, in progress or completed.
    404 if it isn't theirs (or is already gone)."""
    result = await db.execute(sql_delete(Interview).where(*_is_owner(user, interview_id)))
    await db.commit()
    if result.rowcount == 0:
        raise _not_found()
