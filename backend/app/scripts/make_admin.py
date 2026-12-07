"""Makes an existing account an admin, for the first admin of a new database. After that, admins
change roles on the admin page. Register the account in the app first. A closed account (they
left the company, services/accounts.py) is reopened too.

    uv run python -m app.scripts.make_admin someone@langan.com

The change is written to the access log like any other, with "Command line" as who made it.
"""

import asyncio
import sys

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.session import get_sessionmaker
from app.models import User
from app.services import access_log
from app.services.access_changes import recheck
from app.services.accounts import is_closed, reopen_account
from app.services.roles import ADMIN, is_admin

COMMAND_LINE = "Command line"


class NoSuchAccount(Exception):
    pass


async def make_admin(email: str, sessions: async_sessionmaker[AsyncSession] | None = None) -> str:
    """Returns what it did, raises NoSuchAccount if nobody has that email."""
    sessions = sessions or get_sessionmaker()
    async with sessions() as db:
        user = await db.scalar(
            select(User).where(func.lower(User.email) == email.strip().lower()).with_for_update()
        )
        if user is None:
            raise NoSuchAccount(f"No account uses {email}, register it in the app first")
        # an admin who left can't sign in, so it's opened again too
        reopened = is_closed(user)
        if reopened:
            await reopen_account(db, None, user.user_id, actor_name=COMMAND_LINE)
        if is_admin(user):
            await db.commit()
            return f"{user.email} {'is an admin again' if reopened else 'is already an admin'}"
        before = user.role
        user.role = ADMIN
        access_log.record(
            db,
            None,
            "role.changed",
            f"Changed {access_log.name_of(user)}'s role from {before} to {ADMIN}",
            target_user_id=user.user_id,
            details={"from": before, "to": ADMIN},
            actor_name=COMMAND_LINE,
        )
        # admins open every document: a persona paused because they couldn't answers again.
        # its RAPTOR tree catches up on its next rebuild
        await recheck(db, None, users=[user.user_id])
        await db.commit()
        return f"{user.email} is now an admin"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: uv run python -m app.scripts.make_admin someone@langan.com")
    # psycopg's async mode can't use Windows' default event loop
    loop = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    try:
        print(asyncio.run(make_admin(sys.argv[1]), loop_factory=loop))
    except NoSuchAccount as error:
        sys.exit(str(error))
