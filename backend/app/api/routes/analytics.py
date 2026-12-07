from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas import CapturePage, ChatAnalytics
from app.services.ChatStorage.analytics import captures, metrics

router = APIRouter(prefix="/analytics", tags=["analytics"])

MAX_DAYS = 365
# nothing is that old, and a start near year 1 would overflow when we work out the period before it
EARLIEST = date(2000, 1, 1)

Days = Annotated[int, Query(ge=1, le=MAX_DAYS)]
# both days of a picked range, UTC, included. they win over days when sent
Start = Annotated[date | None, Query()]
End = Annotated[date | None, Query()]


def picked_range(days: int, start: date | None, end: date | None) -> tuple[date, date]:
    """First and last UTC day: the last `days` days up to today, or start to end."""
    today = datetime.now(UTC).date()
    if start is None and end is None:
        return today - timedelta(days=days - 1), today
    if start is None or end is None:
        raise HTTPException(422, "Send both start and end, or neither")
    # someone ahead of UTC can already be on tomorrow, so a future end just means today
    end = min(end, today)
    if start < EARLIEST:
        raise HTTPException(422, f"start can't be before {EARLIEST}")
    if start > end:
        raise HTTPException(422, "start must be on or before end (and not in the future)")
    if (end - start).days + 1 > MAX_DAYS:
        raise HTTPException(422, f"Pick at most {MAX_DAYS} days")
    return start, end


# everything the analytics page shows for the picked UTC days (the last `days` days with
# today included, or start to end). admins get all users' chats, everyone else only their own
@router.get("/chat/summary", response_model=ChatAnalytics)
async def chat_summary(
    current_user: CurrentUser,
    db: DbSession,
    days: Days = 30,
    start: Start = None,
    end: End = None,
) -> ChatAnalytics:
    """Return usage totals and ranked panels for the authenticated user's scope."""
    return await metrics.summary(db, current_user, *picked_range(days, start, end))


@router.get("/captures", response_model=CapturePage)
async def capture_page(
    current_user: CurrentUser,
    db: DbSession,
    days: Days = 30,
    start: Start = None,
    end: End = None,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> CapturePage:
    """Documents uploaded and interviews started during the selected UTC days."""
    first, last = picked_range(days, start, end)
    return await captures.page(db, current_user, first, last, cursor, limit)
