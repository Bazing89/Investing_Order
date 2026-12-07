"""The admin page: roles, who can open which documents, the personas and what stops them from
working for their audience, and the access log. Admins only, every
route is a 403 for everyone else. Every change is logged (services/access_log.py), and one that
leaves a live persona with a source its audience can't open pauses it
(services/access_changes.py)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query
from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.orm import aliased, joinedload

from app.api.deps import AdminUser, DbSession, RebuildTrees
from app.models import (
    AccessLog,
    Document,
    DocumentAccess,
    Employee,
    Persona,
    PersonaContributor,
    PersonaGrant,
    PersonaVisibility,
    User,
)
from app.schemas import SharingUpdate, UserBrief
from app.schemas.admin import (
    AccessLogEntry,
    AccessLogPage,
    AccountUpdate,
    AdminDocument,
    AdminDocumentPage,
    AdminPersona,
    AdminPersonaPage,
    AdminUserPage,
    DocumentAccessRead,
    DocumentAccessUpdate,
    DocumentGrant,
    GrantedDocument,
    GrantedPersona,
    PersonaBlockers,
    RoleUpdate,
    UserAccess,
)
from app.schemas.admin import AdminUser as AdminUserRead
from app.services import access_log
from app.services.access_changes import recheck
from app.services.accounts import LAST_ADMIN, close_account, locked_admins, reopen_account
from app.services.persona_access import blockers_of, later
from app.services.persona_sharing import apply_sharing
from app.services.roles import ADMIN
from app.services.search import contains

router = APIRouter(prefix="/admin", tags=["admin"])

# bounded to postgres bigint, so a huge id in the url is a 422 instead of a 500
DocumentId = PersonaId = Annotated[int, Path(ge=1, le=2**63 - 1)]
Search = Annotated[str | None, Query(max_length=100)]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0)]


async def page(db: DbSession, query: Select, limit: int, offset: int) -> tuple[list, int]:
    total = await db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    return list(await db.scalars(query.limit(limit).offset(offset))), total or 0


def label(user: User | None) -> str:
    return access_log.name_of(user) if user else "someone"


# ----people and roles----


# everyone with an account, by name. q matches the name or email
@router.get("/users", response_model=AdminUserPage)
async def list_users(
    admin: AdminUser, db: DbSession, q: Search = None, limit: Limit = 50, offset: Offset = 0
) -> AdminUserPage:
    query = select(User).order_by(User.name, User.email)
    if q and q.strip():
        pattern = contains(q)
        query = query.where(
            or_(User.name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\"))
        )
    users, total = await page(db, query, limit, offset)
    return AdminUserPage(items=[AdminUserRead.model_validate(u) for u in users], total=total)


async def find_user(db: DbSession, user_id: uuid.UUID, *, lock: bool = False) -> User:
    query = select(User).where(User.user_id == user_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    user = await db.scalar(query)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# makes someone an admin, an executive or a regular user. there's always at least one admin who
# can sign in: taking the role from the last one is a 409. an admin can step down while others
# remain
@router.put("/users/{user_id}/role", response_model=AdminUserRead)
async def change_role(
    user_id: uuid.UUID,
    body: RoleUpdate,
    admin: AdminUser,
    db: DbSession,
    rebuild_trees: RebuildTrees,
) -> User:
    admins = await locked_admins(db)
    user = await find_user(db, user_id, lock=True)
    before = user.role
    if before == body.role:
        return user
    if before == ADMIN and admins == [user.user_id]:
        raise HTTPException(status_code=409, detail=LAST_ADMIN)
    user.role = body.role
    access_log.record(
        db,
        admin,
        "role.changed",
        f"Changed {label(user)}'s role from {before} to {body.role}",
        target_user_id=user.user_id,
        details={"from": before, "to": body.role},
    )
    personas: list[int] = []
    if ADMIN in (before, body.role):
        # admins open every document, so the personas this person sees may need pausing (or can
        # answer again)
        personas = await recheck(db, admin, users=[user.user_id])
    await db.commit()
    rebuild_trees(personas)
    return user


# marks someone as having left the company (active false), or reopens their account (true).
# a closed account can't sign in, and everything they uploaded or made stays under their name
# (services/accounts.py). like roles, the last admin who can sign in can't be closed: a 409
@router.put("/users/{user_id}/account", response_model=AdminUserRead)
async def change_account(
    user_id: uuid.UUID, body: AccountUpdate, admin: AdminUser, db: DbSession
) -> User:
    if body.active:
        user = await reopen_account(db, admin, user_id)
    else:
        user = await close_account(db, admin, user_id)
    await db.commit()
    return user


# the documents and personas someone was given by name
@router.get("/users/{user_id}/access", response_model=UserAccess)
async def user_access(user_id: uuid.UUID, admin: AdminUser, db: DbSession) -> UserAccess:
    user = await find_user(db, user_id)
    granter = aliased(User)
    documents = await db.execute(
        select(Document, DocumentAccess.created_at, granter)
        .join(DocumentAccess, DocumentAccess.document_id == Document.id)
        .outerjoin(granter, granter.user_id == DocumentAccess.granted_by)
        .where(DocumentAccess.user_id == user.user_id)
        .order_by(Document.title, Document.id)
    )
    personas = await db.execute(
        select(Persona, PersonaGrant.created_at, granter)
        .join(PersonaGrant, PersonaGrant.persona_id == Persona.id)
        .outerjoin(granter, granter.user_id == PersonaGrant.granted_by)
        .where(PersonaGrant.user_id == user.user_id)
        .order_by(Persona.name, Persona.id)
    )
    return UserAccess(
        user=AdminUserRead.model_validate(user),
        documents=[
            GrantedDocument(
                id=doc.id,
                title=doc.title,
                filename=doc.filename,
                granted_at=at,
                granted_by=access_log.name_of(by) if by else None,
            )
            for doc, at, by in documents
        ],
        personas=[
            GrantedPersona(
                id=persona.id,
                name=persona.name,
                granted_at=at,
                granted_by=access_log.name_of(by) if by else None,
            )
            for persona, at, by in personas
        ],
    )


# ----documents----


# every document, newest first, with its owner (who uploaded it) and how many people were
# given access. q matches the title, file name, the person it's about or the uploader
@router.get("/documents", response_model=AdminDocumentPage)
async def list_documents(
    admin: AdminUser, db: DbSession, q: Search = None, limit: Limit = 50, offset: Offset = 0
) -> AdminDocumentPage:
    uploader = aliased(User)
    query = (
        select(Document)
        .options(joinedload(Document.employee))
        .join(Employee, Employee.id == Document.employee_id)
        .outerjoin(uploader, uploader.user_id == Document.uploaded_by)
        .order_by(Document.uploaded_at.desc(), Document.id.desc())
    )
    if q and q.strip():
        pattern = contains(q)
        query = query.where(
            or_(
                *(
                    column.ilike(pattern, escape="\\")
                    for column in (
                        Document.title,
                        Document.filename,
                        Employee.full_name,
                        uploader.name,
                        uploader.email,
                    )
                )
            )
        )
    docs, total = await page(db, query, limit, offset)
    ids = [d.id for d in docs]
    counts = dict(
        (
            await db.execute(
                select(DocumentAccess.document_id, func.count())
                .where(DocumentAccess.document_id.in_(ids))
                .group_by(DocumentAccess.document_id)
            )
        ).all()
    )
    uploaders = {
        u.user_id: u
        for u in await db.scalars(
            select(User).where(User.user_id.in_({d.uploaded_by for d in docs if d.uploaded_by}))
        )
    }
    items = []
    for doc in docs:
        by = uploaders.get(doc.uploaded_by) if doc.uploaded_by else None
        items.append(
            AdminDocument.model_validate(
                {
                    **{
                        field: getattr(doc, field)
                        for field in AdminDocument.model_fields
                        if hasattr(doc, field) and field not in ("uploader", "grant_count")
                    },
                    "uploader": UserBrief.model_validate(by) if by else None,
                    "grant_count": counts.get(doc.id, 0),
                }
            )
        )
    return AdminDocumentPage(items=items, total=total)


async def find_document(db: DbSession, document_id: int, *, lock: bool = False) -> Document:
    query = select(Document).where(Document.id == document_id)
    if lock:
        # FOR NO KEY UPDATE: grant changes take turns, ingestion and chats carry on meanwhile
        query = query.with_for_update(key_share=True).execution_options(populate_existing=True)
    doc = await db.scalar(query)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


async def access_of(db: DbSession, doc: Document) -> DocumentAccessRead:
    granter = aliased(User)
    rows = await db.execute(
        select(User, DocumentAccess.created_at, granter)
        .join(DocumentAccess, DocumentAccess.user_id == User.user_id)
        .outerjoin(granter, granter.user_id == DocumentAccess.granted_by)
        .where(DocumentAccess.document_id == doc.id)
        .order_by(User.name, User.email)
    )
    return DocumentAccessRead(
        document_id=doc.id,
        confidentiality=doc.confidentiality,
        users=[
            DocumentGrant(
                user_id=user.user_id,
                name=user.name,
                email=user.email,
                granted_at=at,
                granted_by=access_log.name_of(by) if by else None,
            )
            for user, at, by in rows
        ],
    )


# who was given access to the document by name
@router.get("/documents/{document_id}/access", response_model=DocumentAccessRead)
async def get_document_access(
    document_id: DocumentId, admin: AdminUser, db: DbSession
) -> DocumentAccessRead:
    return await access_of(db, await find_document(db, document_id))


# adds and removes grants so exactly these people have one, and logs each one added or
# removed. the caller then rechecks the personas built from it (access_changes.recheck: paused
# if someone who sees one can no longer open it) and rebuilds their trees
async def set_grants(db: DbSession, admin: User, doc: Document, wanted: set[uuid.UUID]) -> None:
    current = set(
        await db.scalars(select(DocumentAccess.user_id).where(DocumentAccess.document_id == doc.id))
    )
    added, removed = wanted - current, current - wanted
    if not added and not removed:
        return
    changed = await db.scalars(select(User).where(User.user_id.in_(added | removed)))
    people = {u.user_id: u for u in changed}
    if added - people.keys():
        raise HTTPException(status_code=404, detail="Colleague not found")
    if removed:
        await db.execute(
            delete(DocumentAccess).where(
                DocumentAccess.document_id == doc.id, DocumentAccess.user_id.in_(removed)
            )
        )
    db.add_all(
        DocumentAccess(document_id=doc.id, user_id=u, granted_by=admin.user_id) for u in added
    )
    for user_id in sorted(added, key=str):
        access_log.record(
            db,
            admin,
            "document.granted",
            f"Gave {label(people[user_id])} access to {doc.title}",
            target_user_id=user_id,
            document_id=doc.id,
        )
    for user_id in sorted(removed, key=str):
        access_log.record(
            db,
            admin,
            "document.revoked",
            f"Took away {label(people.get(user_id))}'s access to {doc.title}",
            target_user_id=user_id,
            document_id=doc.id,
        )


# replaces who has a grant: everyone in user_ids gets one, everyone else's is taken away
@router.put("/documents/{document_id}/access", response_model=DocumentAccessRead)
async def update_document_access(
    document_id: DocumentId,
    body: DocumentAccessUpdate,
    admin: AdminUser,
    db: DbSession,
    rebuild_trees: RebuildTrees,
) -> DocumentAccessRead:
    doc = await find_document(db, document_id, lock=True)
    await set_grants(db, admin, doc, set(body.user_ids))
    personas = await recheck(db, admin, documents=[doc.id])
    await db.commit()
    rebuild_trees(personas)
    return await access_of(db, doc)


# takes one person's grant away (the person's access list on the admin page)
@router.delete("/documents/{document_id}/access/{user_id}", response_model=DocumentAccessRead)
async def revoke_document_access(
    document_id: DocumentId,
    user_id: uuid.UUID,
    admin: AdminUser,
    db: DbSession,
    rebuild_trees: RebuildTrees,
) -> DocumentAccessRead:
    doc = await find_document(db, document_id, lock=True)
    current = set(
        await db.scalars(select(DocumentAccess.user_id).where(DocumentAccess.document_id == doc.id))
    )
    await set_grants(db, admin, doc, current - {user_id})
    personas = await recheck(db, admin, documents=[doc.id])
    await db.commit()
    rebuild_trees(personas)
    return await access_of(db, doc)


# ----personas----
# who can consult one is changed with the persona's own sharing routes (PUT
# /api/personas/{id}/sharing), which admins can use on every persona. a change that would share
# it with someone who can't open its sources is a 409 listing them, and grant-sources below
# grants those and shares it in one go. these list them all and fix what stops one from going,
# or staying, live for its audience


# every persona, by name, with its owner, sharing and state. q matches its name or the owner
@router.get("/personas", response_model=AdminPersonaPage)
async def list_personas(
    admin: AdminUser, db: DbSession, q: Search = None, limit: Limit = 50, offset: Offset = 0
) -> AdminPersonaPage:
    owner = aliased(User)
    query = (
        select(Persona)
        .outerjoin(owner, owner.user_id == Persona.owner_id)
        .order_by(Persona.name, Persona.id)
    )
    if q and q.strip():
        pattern = contains(q)
        query = query.where(
            or_(
                *(
                    column.ilike(pattern, escape="\\")
                    for column in (Persona.name, owner.name, owner.email)
                )
            )
        )
    personas, total = await page(db, query, limit, offset)
    ids = [p.id for p in personas]
    grants = dict(
        (
            await db.execute(
                select(PersonaGrant.persona_id, func.count())
                .where(PersonaGrant.persona_id.in_(ids))
                .group_by(PersonaGrant.persona_id)
            )
        ).all()
    )
    names: dict[int, list[str]] = {i: [] for i in ids}
    rows = await db.execute(
        select(PersonaContributor.persona_id, Employee.full_name)
        .join(Employee, Employee.id == PersonaContributor.employee_id)
        .where(PersonaContributor.persona_id.in_(ids))
        .order_by(Employee.full_name)
    )
    for persona_id, name in rows:
        names[persona_id].append(name)
    owners = {
        u.user_id: u
        for u in await db.scalars(
            select(User).where(User.user_id.in_({p.owner_id for p in personas if p.owner_id}))
        )
    }
    items = []
    for p in personas:
        if p.visibility == PersonaVisibility.PUBLIC:
            availability = "everyone"
        else:
            availability = "named" if grants.get(p.id) else "private"
        by = owners.get(p.owner_id) if p.owner_id else None
        items.append(
            AdminPersona(
                id=p.id,
                name=p.name,
                kind=p.kind,
                published=p.published_at is not None,
                paused=p.paused_at is not None,
                availability=availability,
                grant_count=grants.get(p.id, 0),
                owner=UserBrief.model_validate(by) if by else None,
                contributors=names[p.id],
            )
        )
    return AdminPersonaPage(items=items, total=total)


async def find_persona(db: DbSession, persona_id: int, *, lock: bool = False) -> Persona:
    query = select(Persona).where(Persona.id == persona_id)
    if lock:
        # the same lock as the persona's own sharing routes (persona_access.visible_persona)
        query = query.with_for_update(key_share=True).execution_options(populate_existing=True)
    persona = await db.scalar(query)
    if persona is None:
        raise HTTPException(status_code=404, detail="Persona not found")
    return persona


# what stops the persona from going, or staying, live for the people who'd see it
@router.get("/personas/{persona_id}/blockers", response_model=PersonaBlockers)
async def persona_blockers(
    persona_id: PersonaId, admin: AdminUser, db: DbSession
) -> PersonaBlockers:
    return await blockers_of(db, await find_persona(db, persona_id))


# gives everyone in the persona's audience a grant for each source they can't open, in one go
# (each grant is logged, and a paused persona answers again). with a sharing body (what PUT
# /api/personas/{id}/sharing was refused for), it grants what that audience is missing and then
# shares it that way, all in one save: the admin page's "Grant these and share". not for a
# persona shared with everyone: making each document public is a decision to take one by one
# (PATCH /api/documents/{id})
@router.post("/personas/{persona_id}/grant-sources", response_model=PersonaBlockers)
async def grant_sources(
    persona_id: PersonaId,
    admin: AdminUser,
    db: DbSession,
    rebuild_trees: RebuildTrees,
    body: SharingUpdate | None = None,
) -> PersonaBlockers:
    persona = await find_persona(db, persona_id)
    blockers = await blockers_of(db, persona, sharing=body)
    if blockers.everyone and blockers.documents:
        raise HTTPException(
            status_code=409,
            detail="It's shared with everyone, so its sources have to be public: make them public "
            "one by one, or share it with fewer people",
        )
    # the documents first, in id order, then the persona: the order a change of a document's
    # grants takes them in (recheck locks the personas), so the two never deadlock
    for blocking in sorted(blockers.documents, key=lambda d: d.id):
        doc = await find_document(db, blocking.id, lock=True)
        current = set(
            await db.scalars(
                select(DocumentAccess.user_id).where(DocumentAccess.document_id == doc.id)
            )
        )
        await set_grants(db, admin, doc, current | {u.user_id for u in blocking.missing})
    if body is not None:
        persona = await find_persona(db, persona_id, lock=True)
        await apply_sharing(db, admin, persona, body)
        persona.updated_at = later(persona.updated_at)
    # this persona too, even with nothing to grant: one paused before a source was deleted, say,
    # answers again
    personas = await recheck(
        db, admin, documents=[d.id for d in blockers.documents], personas=[persona.id]
    )
    await db.commit()
    rebuild_trees(personas)
    return await blockers_of(db, persona)


# ----the access log----


# every change of access, newest first, 50 at a time. ?before= takes the next_before of the
# page before it
@router.get("/log", response_model=AccessLogPage)
async def read_log(
    admin: AdminUser,
    db: DbSession,
    before: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
    limit: Limit = 50,
) -> AccessLogPage:
    query = select(AccessLog).order_by(AccessLog.id.desc()).limit(limit + 1)
    if before is not None:
        query = query.where(AccessLog.id < before)
    entries = list(await db.scalars(query))
    more = len(entries) > limit
    entries = entries[:limit]
    return AccessLogPage(
        items=[AccessLogEntry.model_validate(e) for e in entries],
        next_before=entries[-1].id if more else None,
    )
