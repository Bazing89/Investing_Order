from typing import Annotated

from fastapi import APIRouter, Query, Response
from sqlalchemy import or_, select

from app.api.deps import CurrentUser, DbSession
from app.models import Employee, User
from app.schemas import UserBrief, UserRead
from app.services.accounts import close_account
from app.services.search import contains

router = APIRouter(prefix="/users", tags=["users"])


# returns whoever the token belongs to, 401 without a valid token. employee_id is their own
# employee profile (made by their first upload or interview), None until they have one
@router.get("/me", response_model=UserRead)
async def read_me(current_user: CurrentUser, db: DbSession) -> UserRead:
    employee_id = await db.scalar(
        select(Employee.id).where(Employee.user_id == current_user.user_id)
    )
    return UserRead.model_validate(current_user).model_copy(update={"employee_id": employee_id})


# "I'm leaving the company": closes your own account (services/accounts.py). you're signed out
# for good, and what you uploaded and made stays under your name. a 409 for the last admin
@router.post("/me/leave", status_code=204)
async def leave(current_user: CurrentUser, db: DbSession) -> Response:
    await close_account(db, current_user, current_user.user_id)
    await db.commit()
    return Response(status_code=204)


# colleagues to share a persona with, by name or email: at least 2 characters, at most 10
# matches, never yourself or anyone who left. only names and emails, nothing else about them
@router.get("/search", response_model=list[UserBrief])
async def search_users(
    current_user: CurrentUser,
    db: DbSession,
    q: Annotated[str, Query(min_length=2, max_length=100)],
) -> list[User]:
    pattern = contains(q)
    users = await db.scalars(
        select(User)
        .where(
            User.user_id != current_user.user_id,
            User.left_at.is_(None),
            or_(User.name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\")),
        )
        .order_by(User.name, User.email)
        .limit(10)
    )
    return list(users)
