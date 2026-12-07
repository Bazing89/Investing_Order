"""Bounded capture reporting, scoped to the contributing account."""

from datetime import UTC, date, datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy import (
    Integer,
    String,
    and_,
    cast,
    exists,
    func,
    literal,
    or_,
    select,
    true,
    union_all,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, Employee, Interview, InterviewTurnRow, User
from app.schemas import CaptureItem, CapturePage
from app.services.roles import is_admin


def parse_cursor(cursor: str):
    try:
        stamp, kind, row_id = cursor.split("|")
        created_at = datetime.fromisoformat(stamp)
        if created_at.tzinfo is None or kind not in {"document", "interview"} or not row_id:
            raise ValueError
        # postgres refuses NUL and the other control characters in text, which was a 500
        if not row_id.isprintable():
            raise ValueError
        return created_at, kind, row_id
    except ValueError:
        raise HTTPException(422, "Invalid capture cursor") from None


async def page(
    db: AsyncSession, user: User, first: date, last: date, cursor: str | None, limit: int
):
    # both UTC days included, so the window runs to midnight after the last one
    start = datetime.combine(first, time(), UTC)
    end = datetime.combine(last + timedelta(days=1), time(), UTC)
    # Suppress only interviews eligible for this same window and account scope.
    # Detached transcripts remain documents, regardless of their doc_type.
    linked = exists().where(
        Interview.document_id == Document.id,
        Interview.created_at >= start,
        Interview.created_at < end,
        true() if is_admin(user) else Interview.user_id == user.user_id,
    )
    documents = (
        select(
            literal("document").label("kind"),
            cast(Document.id, String).label("id"),
            Document.title.label("title"),
            Document.uploaded_by.label("user_id"),
            func.coalesce(User.name, User.email, "Unknown account").label("user"),
            Document.employee_id.label("employee_id"),
            Employee.full_name.label("employee"),
            Document.status.label("status"),
            literal(None).label("confirmed_at"),
            cast(literal(None), Integer).label("turns"),
            Document.uploaded_at.label("created_at"),
        )
        .select_from(Document)
        .outerjoin(User, User.user_id == Document.uploaded_by)
        .outerjoin(Employee, Employee.id == Document.employee_id)
        .where(
            Document.uploaded_at >= start,
            Document.uploaded_at < end,
            ~linked,
            true() if is_admin(user) else Document.uploaded_by == user.user_id,
        )
    )
    turns = (
        select(func.count())
        .where(InterviewTurnRow.interview_id == Interview.interview_id)
        .correlate(Interview)
        .scalar_subquery()
    )
    interviews = (
        select(
            literal("interview").label("kind"),
            cast(Interview.interview_id, String).label("id"),
            func.coalesce(Interview.subject, Interview.target_persona, "Interview").label("title"),
            Interview.user_id.label("user_id"),
            func.coalesce(User.name, User.email, "Unknown account").label("user"),
            Interview.employee_id.label("employee_id"),
            Employee.full_name.label("employee"),
            cast(Interview.status, String).label("status"),
            Interview.confirmed_at,
            turns.label("turns"),
            Interview.created_at,
        )
        .select_from(Interview)
        .outerjoin(User, User.user_id == Interview.user_id)
        .outerjoin(Employee, Employee.id == Interview.employee_id)
        .where(
            Interview.created_at >= start,
            Interview.created_at < end,
            true() if is_admin(user) else Interview.user_id == user.user_id,
        )
    )
    combined = union_all(documents, interviews).subquery()
    query = select(combined)
    if cursor is not None:
        stamp, kind, row_id = parse_cursor(cursor)
        query = query.where(
            or_(
                combined.c.created_at < stamp,
                and_(combined.c.created_at == stamp, combined.c.kind > kind),
                and_(
                    combined.c.created_at == stamp, combined.c.kind == kind, combined.c.id > row_id
                ),
            )
        )
    rows = (
        (
            await db.execute(
                query.order_by(combined.c.created_at.desc(), combined.c.kind, combined.c.id).limit(
                    limit + 1
                )
            )
        )
        .mappings()
        .all()
    )
    last = rows[limit - 1] if len(rows) > limit else None
    return CapturePage(
        items=[CaptureItem(**row) for row in rows[:limit]],
        next_cursor=(
            f"{last['created_at'].isoformat()}|{last['kind']}|{last['id']}" if last else None
        ),
        scope="all" if is_admin(user) else "own",
    )
