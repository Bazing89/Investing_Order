"""Who can consult a persona: private (only the owner, contributors and admins), named (those
and the colleagues granted it) or everyone (every signed-in colleague, see
persona_access.persona_visible_to). None of these opens the documents behind the persona.

Used by the persona's own sharing routes (routes/personas.py) and by the admin page's "grant
and share" (routes/admin.py)."""

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Persona, PersonaGrant, PersonaVisibility, User
from app.schemas import SharingRead, SharingUpdate, UserBrief
from app.services import access_log

SHARED_WITH = {
    "everyone": "everyone",
    "named": "named colleagues",
    "private": "only its owner and contributors",
}


async def sharing_of(db: AsyncSession, persona: Persona) -> SharingRead:
    users = list(
        await db.scalars(
            select(User)
            .join(PersonaGrant, PersonaGrant.user_id == User.user_id)
            .where(PersonaGrant.persona_id == persona.id)
            .order_by(User.name, User.email)
        )
    )
    if persona.visibility == PersonaVisibility.PUBLIC:
        availability = "everyone"
    else:
        availability = "named" if users else "private"
    return SharingRead(
        availability=availability,
        published=persona.published_at is not None,
        users=[UserBrief.model_validate(u) for u in users],
    )


# sets who can consult it. the grants list is replaced: everyone and private clear it, so the
# one setting the page shows is the one that applies. an unknown user id is a 404. a change is
# logged (access_log.py). the caller checks the new audience can open its sources
# (persona_access.built_for_its_audience) and commits
async def apply_sharing(
    db: AsyncSession, user: User, persona: Persona, body: SharingUpdate
) -> None:
    wanted = set(body.user_ids)
    if wanted:
        found = set(await db.scalars(select(User.user_id).where(User.user_id.in_(wanted))))
        if found != wanted:
            raise HTTPException(status_code=404, detail="Colleague not found")
    current = set(
        await db.scalars(select(PersonaGrant.user_id).where(PersonaGrant.persona_id == persona.id))
    )
    if persona.visibility == PersonaVisibility.PUBLIC:
        before = "everyone"
    else:
        before = "named" if current else "private"
    if current - wanted:
        await db.execute(
            delete(PersonaGrant).where(
                PersonaGrant.persona_id == persona.id, PersonaGrant.user_id.in_(current - wanted)
            )
        )
    db.add_all(
        PersonaGrant(persona_id=persona.id, user_id=u, granted_by=user.user_id)
        for u in wanted - current
    )
    everyone = body.availability == "everyone"
    persona.visibility = PersonaVisibility.PUBLIC if everyone else PersonaVisibility.PRIVATE
    added, removed = wanted - current, current - wanted
    if before == body.availability and not added and not removed:
        return
    rows = await db.execute(
        select(User.user_id, User.email).where(User.user_id.in_(added | removed))
    )
    emails = {user_id: email for user_id, email in rows}
    access_log.record(
        db,
        user,
        "persona.sharing",
        f"Shared {persona.name} with {SHARED_WITH[body.availability]}",
        persona_id=persona.id,
        details={
            "from": before,
            "to": body.availability,
            "added": sorted(emails.get(u, str(u)) for u in added),
            "removed": sorted(emails.get(u, str(u)) for u in removed),
        },
    )
