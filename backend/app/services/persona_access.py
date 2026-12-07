"""Who can see a persona, manage it, review its drafts, and which of its sources they can
read. Fail closed, like document_access: anything not listed here is hidden."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import ColumnElement, and_, case, exists, null, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Document,
    Employee,
    Persona,
    PersonaContributor,
    PersonaGrant,
    PersonaKind,
    PersonaRevision,
    PersonaVisibility,
    User,
)
from app.models import PersonaSource as Source
from app.schemas import SharingUpdate, UserBrief
from app.schemas.admin import BlockingDocument, PersonaBlockers
from app.services.document_access import visible_to
from app.services.roles import is_admin, sees_every_shared_persona


# who can see a persona: admins see all of them, the owner and the people it's built from
# (contributors) also see drafts, everyone else only sees published ones that they were
# granted or that are shared with everyone. "everyone" means every executive, but for regular
# users only the team (sector) personas: someone else's individual persona needs a grant
def persona_visible_to(user: User) -> ColumnElement[bool]:
    if is_admin(user):
        return true()
    own_profile = select(Employee.id).where(Employee.user_id == user.user_id)
    contributor = exists().where(
        PersonaContributor.persona_id == Persona.id,
        PersonaContributor.employee_id.in_(own_profile),
    )
    granted = exists().where(
        PersonaGrant.persona_id == Persona.id, PersonaGrant.user_id == user.user_id
    )
    shared = Persona.visibility == PersonaVisibility.PUBLIC
    if not sees_every_shared_persona(user):
        shared = and_(shared, Persona.kind == PersonaKind.TEAM)
    published = Persona.published_at.is_not(None)
    return or_(
        Persona.owner_id == user.user_id,
        contributor,
        and_(published, or_(shared, granted)),
    )


# what analytics shows in place of a persona's name
NO_PERSONA = "All documents"
UNAVAILABLE_PERSONA = "Unavailable persona"


# the persona's name, or "Unavailable persona" when this user can't see it. pass the chat's
# persona_id column too when a chat may have none, those show as "All documents".
# needs Persona joined
def visible_name(user: User, persona_id: ColumnElement | None = None) -> ColumnElement:
    name = case((persona_visible_to(user), Persona.name), else_=UNAVAILABLE_PERSONA)
    return name if persona_id is None else case((persona_id.is_(None), NO_PERSONA), else_=name)


# the persona's kind (one person or a team) when this user can see it, NULL otherwise, so a
# persona they can't open doesn't give away what it is. NULL too when no persona was joined
def visible_kind(user: User) -> ColumnElement:
    return case((persona_visible_to(user), Persona.kind), else_=null())


# the persona if this user can see it. 404 otherwise, the same as one that doesn't exist,
# so ids can't be probed. lock holds the row until commit (see managed_persona)
async def visible_persona(
    db: AsyncSession,
    user: User,
    persona_id: int,
    *,
    lock: Literal["edit", "delete"] | None = None,
) -> Persona:
    query = select(Persona).where(Persona.id == persona_id, persona_visible_to(user))
    if lock == "edit":
        # FOR NO KEY UPDATE: edits take turns, but people can still start chats with it meanwhile
        query = query.with_for_update(key_share=True)
    elif lock == "delete":
        # FOR UPDATE also holds off new chats with it, so "nobody chatted" stays true until gone
        query = query.with_for_update()
    if lock:
        # after waiting for the lock, use the row as it is now (another save may have changed
        # it), not the copy this session loaded before
        query = query.execution_options(populate_existing=True)
    persona = await db.scalar(query)
    if persona is None:
        raise HTTPException(status_code=404, detail="Persona not found")
    return persona


# the owner or an admin: may edit, share, publish and delete it
def can_manage(user: User, persona: Persona) -> bool:
    return is_admin(user) or persona.owner_id == user.user_id


# may this user approve or reject the persona's drafts, given the logins of the people it's
# built from? admins can. otherwise only one of those people, and the owner only for a persona
# of nobody but themselves: an owner can't sign off a persona of someone else
def may_review(user: User, persona: Persona, logins: set[uuid.UUID | None]) -> bool:
    if is_admin(user):
        return True
    if user.user_id not in logins:
        return False
    return persona.owner_id != user.user_id or logins == {user.user_id}


async def can_review(db: AsyncSession, user: User, persona: Persona) -> bool:
    if is_admin(user):
        return True  # no need to look up the contributors
    logins = await db.scalars(
        select(Employee.user_id)
        .join(PersonaContributor, PersonaContributor.employee_id == Employee.id)
        .where(PersonaContributor.persona_id == persona.id)
    )
    return may_review(user, persona, set(logins))


# the persona if this user may manage it. 404 if they can't see it at all, 403 if they can
# see it but it isn't theirs to change. every owner or admin change goes through here and
# locks the row until it commits, so two saves at once (a double click) take turns instead of
# colliding, and a save that waited on a delete gets the 404. approve and reject take the same
# lock (reviewing_persona)
async def managed_persona(
    db: AsyncSession, user: User, persona_id: int, *, deleting: bool = False
) -> Persona:
    # the 403 comes before the lock, so someone who can only view it can't hold it locked
    # (the owner never changes, so checking first is safe)
    if not can_manage(user, await visible_persona(db, user, persona_id)):
        raise HTTPException(status_code=403, detail="Only the owner or an admin can do that")
    return await visible_persona(db, user, persona_id, lock="delete" if deleting else "edit")


# may this user make it available and choose who can consult it? whoever can manage it, and
# the people it's built from: Jane can share her own persona, and anyone interviewed for a role
# can share the role's persona. logins are the contributors' user ids
def may_share(user: User, persona: Persona, logins: set[uuid.UUID | None]) -> bool:
    return can_manage(user, persona) or user.user_id in logins


async def can_share(db: AsyncSession, user: User, persona: Persona) -> bool:
    if can_manage(user, persona):
        return True
    return await db.scalar(
        select(
            exists().where(
                PersonaContributor.persona_id == persona.id,
                PersonaContributor.employee_id == Employee.id,
                Employee.user_id == user.user_id,
            )
        )
    )


# the persona if this user may share it, locked like managed_persona. checked again after the
# lock, so a contributor taken off it at the same moment gets the 403
async def sharing_persona(db: AsyncSession, user: User, persona_id: int) -> Persona:
    if not await can_share(db, user, await visible_persona(db, user, persona_id)):
        raise _not_a_sharer()
    persona = await visible_persona(db, user, persona_id, lock="edit")
    if not await can_share(db, user, persona):
        raise _not_a_sharer()
    return persona


def _not_a_sharer() -> HTTPException:
    return HTTPException(
        status_code=403,
        detail="Only its owner, the people it's built from and admins can share it",
    )


# the next updated_at: now, but always at least a millisecond after the last one, so two quick
# saves never share a value and the stale-page checks can tell them apart
def later(last: datetime | None) -> datetime:
    now = datetime.now(UTC)
    return max(now, last + timedelta(milliseconds=1)) if last else now


def _not_a_reviewer() -> HTTPException:
    return HTTPException(
        status_code=403,
        detail="Only an admin or its contributors can review it, its owner only if it's "
        "just about them",
    )


# the persona if this user may approve or reject its drafts, locked like managed_persona.
# checked before the lock, so someone who can only view it never holds it locked, and again
# after it: an admin who changes the contributors at the same moment either saves first (then
# a reviewer they removed gets the 403 here) or waits until this decision is saved
async def reviewing_persona(db: AsyncSession, user: User, persona_id: int) -> Persona:
    if not await can_review(db, user, await visible_persona(db, user, persona_id)):
        raise _not_a_reviewer()
    persona = await visible_persona(db, user, persona_id, lock="edit")
    if not await can_review(db, user, persona):
        # waiting for the lock hands back the row but not who's on it now, so check whether
        # they can still see it: someone taken off a draft gets the same 404 as anyone else
        await visible_persona(db, user, persona_id)
        raise _not_a_reviewer()
    return persona


# where-clause for the documents everyone who may read the persona's profile can open: anyone
# at all for a public persona (public documents only), otherwise its owner, the people it's
# built from and the people granted it (admins read everything anyway). its drafts and RAPTOR
# tree are built only from these, so the profile and the summaries never show one of those
# people a document they can't open
async def readable_by_its_audience(db: AsyncSession, persona: Persona) -> ColumnElement[bool]:
    viewers = await audience(db, persona)
    if not viewers:
        # everyone, or nobody to check against yet (and anyone could join later): only what
        # everyone can read
        return Document.confidentiality == "public"
    return and_(*(visible_to(viewer) for viewer in viewers))


# the people who may read the persona's profile: its owner, the people it's built from and the
# people granted it. None for a public persona, whose audience is everyone. with sharing, the
# audience it would have with that sharing instead (checked before the change is made)
async def audience(
    db: AsyncSession, persona: Persona, sharing: SharingUpdate | None = None
) -> list[User] | None:
    everyone = persona.visibility == PersonaVisibility.PUBLIC
    granted = select(PersonaGrant.user_id).where(PersonaGrant.persona_id == persona.id)
    if sharing is not None:
        everyone = sharing.availability == "everyone"
        granted = list(sharing.user_ids)
    if everyone:
        return None
    contributors = (
        select(Employee.user_id)
        .join(PersonaContributor, PersonaContributor.employee_id == Employee.id)
        .where(PersonaContributor.persona_id == persona.id)
    )
    return list(
        await db.scalars(
            select(User)
            .where(
                or_(
                    User.user_id == persona.owner_id,
                    User.user_id.in_(contributors),
                    User.user_id.in_(granted),
                )
            )
            .order_by(User.name, User.email)
        )
    )


# which of these documents fail the where-clause (visible_to, or the one above). only
# documents that still exist count: a deleted one can't be opened by anyone, so it never
# decides who may see what, and the chat already skips what was made from it (retrieval.py).
# a version keeps the ids it was built from even after one of them is deleted
async def cannot_open(db: AsyncSession, ids: set[int], readable: ColumnElement[bool]) -> set[int]:
    if not ids:
        return set()
    existing = select(Document.id).where(Document.id.in_(ids))
    return set(await db.scalars(existing.except_(existing.where(readable))))


# can everyone who may read the persona's profile open every document this version was built
# from? checked when it's published and when the people who'd see it change. a version built
# from nothing (written by hand) always can
async def built_for_its_audience(
    db: AsyncSession, persona: Persona, revision: PersonaRevision
) -> bool:
    ids = set(revision.source_document_ids)
    return not await cannot_open(db, ids, await readable_by_its_audience(db, persona))


# the version that has to work for the persona's audience: the live one, otherwise the newest
async def version_to_check(db: AsyncSession, persona: Persona) -> PersonaRevision | None:
    if persona.published_revision_id is not None:
        return await db.get(PersonaRevision, persona.published_revision_id)
    return await db.scalar(
        select(PersonaRevision)
        .where(PersonaRevision.persona_id == persona.id)
        .order_by(PersonaRevision.number.desc())
        .limit(1)
    )


# what built_for_its_audience says no about, spelled out: the documents the version (by default
# version_to_check) was built from that someone in the persona's audience can't open, and who.
# the same rule one viewer at a time: a document is in the AND of everyone's visible_to exactly
# when each of them can open it. admins open everything, so they're never missing. with
# sharing, for the audience it would have with that sharing
async def blockers_of(
    db: AsyncSession,
    persona: Persona,
    revision: PersonaRevision | None = None,
    sharing: SharingUpdate | None = None,
) -> PersonaBlockers:
    revision = revision or await version_to_check(db, persona)
    ids = set(revision.source_document_ids) if revision else set()
    viewers = await audience(db, persona, sharing)
    missing: dict[int, list[User]] = {}
    if not viewers:  # everyone (or nobody yet): only public documents work
        public = Document.confidentiality == "public"
        missing = {i: [] for i in await cannot_open(db, ids, public)}
    else:
        for viewer in viewers:
            for i in await cannot_open(db, ids, visible_to(viewer)):
                missing.setdefault(i, []).append(viewer)
    docs = await db.scalars(
        select(Document).where(Document.id.in_(list(missing))).order_by(Document.title)
    )
    return PersonaBlockers(
        persona_id=persona.id,
        revision=revision.number if revision else None,
        everyone=not viewers,
        documents=[
            BlockingDocument(
                id=doc.id,
                title=doc.title,
                confidentiality=doc.confidentiality,
                missing=[UserBrief.model_validate(u) for u in missing[doc.id]],
            )
            for doc in docs
        ],
    )


# the 409 for a change that would leave someone who'd see the persona unable to open a source
# of this version. admins also get what's missing and for whom, so the admin page can grant it
# (POST /api/admin/personas/{id}/grant-sources). anyone else gets only the message: the list
# could name documents they can't open themselves
async def audience_conflict(
    db: AsyncSession, user: User, persona: Persona, revision: PersonaRevision, message: str
) -> HTTPException:
    if not is_admin(user):
        return HTTPException(status_code=409, detail=message)
    blockers = await blockers_of(db, persona, revision)
    return HTTPException(
        status_code=409,
        detail={"message": message, "blockers": blockers.model_dump(mode="json")},
    )


# ids of the persona's sources this user may read. seeing a persona never opens its
# documents: a private source stays hidden unless the document rules allow it
def readable_sources(user: User, persona_id: int):
    return (
        select(Document.id)
        .join(Source, Source.document_id == Document.id)
        .where(Source.persona_id == persona_id, visible_to(user))
    )
