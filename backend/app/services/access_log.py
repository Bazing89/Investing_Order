"""The access log: every change of who can see or do what, newest first on the admin page.

An entry is added to the caller's session, so it's saved in the same transaction as the change
it describes: a change that's rolled back leaves no entry, and a saved change always has one.
Names and titles are kept as they were at the time (AccessLog in models.py).
"""

import uuid
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AccessLog, User

Action = Literal[
    "role.changed",  # someone's role (roles.py)
    "account.closed",  # someone left the company (accounts.py)
    "account.reopened",  # and an admin opened their account again
    "document.granted",  # an admin let someone open a document
    "document.revoked",  # and took it back
    "document.visibility",  # a document was made public or private
    "persona.sharing",  # who can consult a persona changed
    "persona.contributors",  # the people a persona is built from changed
    "persona.paused",  # it stopped answering after an access change (access_changes.py)
    "persona.resumed",  # and answers again
]

SYSTEM = "System"  # the actor for changes the app makes itself


def name_of(user: User | None) -> str:
    if user is None:
        return SYSTEM
    return user.name or user.email


def record(
    db: AsyncSession,
    actor: User | None,
    action: Action,
    summary: str,
    *,
    target_user_id: uuid.UUID | None = None,
    document_id: int | None = None,
    persona_id: int | None = None,
    details: dict | None = None,
    actor_name: str | None = None,
) -> None:
    db.add(
        AccessLog(
            actor_id=actor.user_id if actor else None,
            actor=actor_name or name_of(actor),
            action=action,
            summary=summary,
            target_user_id=target_user_id,
            document_id=document_id,
            persona_id=persona_id,
            details=details or {},
        )
    )
