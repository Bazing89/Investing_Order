"""What an access change does to the published personas it touches.

A persona's live version was built from documents everyone who'd see it could open
(persona_access.built_for_its_audience). Two kinds of change can break that, and they're
handled differently:

- A change to the documents or the people: an admin makes one of its sources private, takes
  back a grant, or takes away someone's admin role. The change is allowed, and every published
  persona it leaves with a source someone in its audience can't open is paused: it stops
  answering, chats get a friendly "unavailable" message, and the admin page shows it. Once
  everyone can open its sources again (say the grant is given back), it answers again by
  itself. Publishing it again also clears the pause.
- A change to the persona's own audience (its sharing or contributors): refused with a 409
  (persona_access.audience_conflict), so it never goes live for someone who can't open its
  sources. Admins get the list of what's missing and can grant it in the same step.

Deleting a source never pauses a persona: nobody can open a deleted document, so it doesn't
count (persona_access.cannot_open). It can let a paused one answer again.

recheck() runs in the caller's transaction, after the change and before the commit, so the
pause is saved together with the change that caused it (and logged with it).
"""

import uuid
from collections.abc import Collection
from datetime import UTC, datetime

from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Employee,
    Persona,
    PersonaContributor,
    PersonaGrant,
    PersonaRevision,
    PersonaSource,
    User,
)
from app.services import access_log
from app.services.persona_access import built_for_its_audience

UNAVAILABLE = "This persona is unavailable right now, we're working on the issue"


async def recheck(
    db: AsyncSession,
    actor: User | None,
    *,
    documents: Collection[int] = (),
    users: Collection[uuid.UUID] = (),
    personas: Collection[int] = (),
) -> list[int]:
    """Pauses or resumes the personas affected by a change to these documents' access, or to
    what these people can open, and these personas themselves.

    Returns:
        The personas touched, whose RAPTOR trees should be rebuilt once the caller commits:
        what their audience can open decides what the tree is built from.
    """
    if not documents and not users and not personas:
        return []
    await db.flush()  # the session doesn't autoflush, and the checks must see the change
    touched = []
    if documents:
        documents = list(documents)
        touched += [
            exists().where(
                PersonaSource.persona_id == Persona.id, PersonaSource.document_id.in_(documents)
            ),
            exists().where(
                PersonaRevision.id == Persona.published_revision_id,
                PersonaRevision.source_document_ids.overlap(documents),
            ),
        ]
    if users:
        users = list(users)
        touched += [
            Persona.owner_id.in_(users),
            exists().where(
                PersonaContributor.persona_id == Persona.id,
                PersonaContributor.employee_id == Employee.id,
                Employee.user_id.in_(users),
            ),
            exists().where(PersonaGrant.persona_id == Persona.id, PersonaGrant.user_id.in_(users)),
        ]
    if personas:
        touched.append(Persona.id.in_(list(personas)))
    # locked in id order, so two changes at once take turns the same way and can't deadlock
    found = list(
        await db.scalars(
            select(Persona)
            .where(or_(*touched))
            .order_by(Persona.id)
            .with_for_update(key_share=True)
            .execution_options(populate_existing=True)
        )
    )
    now = datetime.now(UTC)
    for persona in found:
        if persona.published_revision_id is None:
            continue  # nobody chats with a draft, it's checked again when it's published
        live = await db.get(PersonaRevision, persona.published_revision_id)
        fine = live is None or await built_for_its_audience(db, persona, live)
        if not fine and persona.paused_at is None:
            persona.paused_at = now
            access_log.record(
                db,
                None,
                "persona.paused",
                f"Paused {persona.name}: some of the people who can see it can't open all of "
                "its sources",
                persona_id=persona.id,
                details={"caused_by": access_log.name_of(actor)},
            )
        elif fine and persona.paused_at is not None:
            persona.paused_at = None
            access_log.record(
                db,
                None,
                "persona.resumed",
                f"{persona.name} is answering again: everyone who can see it can open its sources",
                persona_id=persona.id,
                details={"caused_by": access_log.name_of(actor)},
            )
    return [persona.id for persona in found]
