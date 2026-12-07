"""Leaving the company, and coming back.

Someone who's leaving closes their own account (POST /api/users/me/leave), or an admin closes it
for them on the admin page. A closed account (users.left_at set) can't sign in, and a token it
already has stops working on its next request (deps.get_current_user). Nothing else changes:
their documents stay under their name, and their personas, grants and chats stay as they are, so
an admin can hand them on. An admin can reopen the account, and it works as before.

There's always at least one admin who can sign in: the last one can't leave or be closed, the
same as they can't step down (routes/admin.py change_role).
"""

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.services import access_log
from app.services.roles import ADMIN

LAST_ADMIN = "This is the only admin, make someone else an admin first"


def is_closed(user: User) -> bool:
    return user.left_at is not None


# the admins who can still sign in, every row locked in one order before counting: two admins
# demoting or closing each other at the same moment take turns, so the second one sees only one
# admin left
async def locked_admins(db: AsyncSession) -> list[uuid.UUID]:
    return list(
        await db.scalars(
            select(User.user_id)
            .where(User.role == ADMIN, User.left_at.is_(None))
            .order_by(User.user_id)
            .with_for_update()
        )
    )


async def _locked_user(db: AsyncSession, user_id: uuid.UUID) -> User:
    user = await db.scalar(
        select(User)
        .where(User.user_id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# closes the account in the caller's transaction. actor is whoever did it: the person
# themselves, or an admin. closing one that's already closed changes nothing
async def close_account(db: AsyncSession, actor: User, user_id: uuid.UUID) -> User:
    admins = await locked_admins(db)
    user = await _locked_user(db, user_id)
    if is_closed(user):
        return user
    if admins == [user.user_id]:
        raise HTTPException(status_code=409, detail=LAST_ADMIN)
    user.left_at = datetime.now(UTC)
    name = access_log.name_of(user)
    access_log.record(
        db,
        actor,
        "account.closed",
        f"{name} left the company"
        if actor.user_id == user.user_id
        else f"Marked {name} as having left the company",
        target_user_id=user.user_id,
    )
    return user


# an admin opens a closed account again. one that's open changes nothing. actor_name is for
# the command line (make_admin), which has no account of its own
async def reopen_account(
    db: AsyncSession, actor: User | None, user_id: uuid.UUID, *, actor_name: str | None = None
) -> User:
    user = await _locked_user(db, user_id)
    if not is_closed(user):
        return user
    user.left_at = None
    access_log.record(
        db,
        actor,
        "account.reopened",
        f"Reopened {access_log.name_of(user)}'s account",
        target_user_id=user.user_id,
        actor_name=actor_name,
    )
    return user
