import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Path, Response
from pydantic import ValidationError
from sqlalchemy import delete, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import joinedload

from app.api.deps import CurrentUser, DbSession, RebuildTrees
from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.models import (
    ChatConversation,
    Document,
    Employee,
    Persona,
    PersonaContributor,
    PersonaKind,
    PersonaReviewStatus,
    PersonaRevision,
    PersonaSource,
    PersonaVisibility,
    User,
)
from app.schemas import (
    ApproveRequest,
    DocumentRead,
    DraftSubmit,
    DraftUpdate,
    EmployeeSummary,
    PersonaCreate,
    PersonaDetail,
    PersonaRead,
    PersonaRevisionRead,
    PersonaUpdate,
    RejectRequest,
    SharingRead,
    SharingUpdate,
    SuggestedQuestions,
)
from app.services import access_log, persona_builder, persona_draft, persona_questions
from app.services.document_access import visible_to
from app.services.persona_access import (
    audience_conflict,
    built_for_its_audience,
    can_manage,
    can_review,
    can_share,
    cannot_open,
    later,
    managed_persona,
    may_review,
    may_share,
    persona_visible_to,
    readable_sources,
    reviewing_persona,
    sharing_persona,
    visible_persona,
)
from app.services.persona_sharing import apply_sharing, sharing_of
from app.services.retrieval import searchable_document
from app.services.roles import can_create_personas, is_admin

router = APIRouter(prefix="/personas", tags=["personas"])
# bounded to postgres bigint, so a huge id in the url is a 422 instead of a 500
PersonaId = Annotated[int, Path(ge=1, le=2**63 - 1)]


OPEN_STATUSES = [PersonaReviewStatus.DRAFT, PersonaReviewStatus.IN_REVIEW]


# builds the response for some personas in 2 queries: their contributors, and how many of
# their sources this user can read (and how many of those the chat can search right now)
async def describe(db: DbSession, user: User, personas: list[Persona]) -> list[PersonaRead]:
    ids = [p.id for p in personas]
    contributors: dict[int, list[EmployeeSummary]] = {i: [] for i in ids}
    logins: dict[int, set[uuid.UUID | None]] = {i: set() for i in ids}
    rows = await db.execute(
        select(PersonaContributor.persona_id, Employee)
        .join(Employee, Employee.id == PersonaContributor.employee_id)
        .where(PersonaContributor.persona_id.in_(ids))
        .order_by(Employee.full_name)
    )
    for persona_id, employee in rows:
        contributors[persona_id].append(EmployeeSummary.model_validate(employee))
        logins[persona_id].add(employee.user_id)

    counts: dict[int, tuple[int, int]] = {i: (0, 0) for i in ids}
    rows = await db.execute(
        select(
            PersonaSource.persona_id,
            func.count(),
            func.count().filter(searchable_document(get_settings().embed_model)),
        )
        .join(Document, Document.id == PersonaSource.document_id)
        .where(PersonaSource.persona_id.in_(ids), visible_to(user))
        .group_by(PersonaSource.persona_id)
    )
    for persona_id, total, indexed in rows:
        counts[persona_id] = (total, indexed)

    return [
        PersonaRead(
            id=p.id,
            name=p.name,
            kind=p.kind,
            description=p.description,
            visibility=p.visibility,
            published=p.published_at is not None,
            published_at=p.published_at,
            paused=p.paused_at is not None,
            contributors=contributors[p.id],
            source_count=counts[p.id][0],
            indexed_count=counts[p.id][1],
            ready=counts[p.id][1] > 0,
            updated_at=p.updated_at,
            can_manage=can_manage(user, p),
            can_review=may_review(user, p, logins[p.id]),
            can_share=may_share(user, p, logins[p.id]),
        )
        for p in personas
    ]


# one persona with the published profile colleagues chat with. while it's paused, the profile
# is only shown to people who can open every source it was built from: it was paused because
# someone who sees it can't
async def detail(db: DbSession, user: User, persona: Persona) -> PersonaDetail:
    summary = (await describe(db, user, [persona]))[0]
    profile = None
    if persona.published_revision_id is not None:
        live = await db.get(PersonaRevision, persona.published_revision_id)
        if live is not None:
            ids = set(live.source_document_ids)
            if persona.paused_at is None or not await cannot_open(db, ids, visible_to(user)):
                profile = live.profile
    return PersonaDetail(**summary.model_dump(), profile=profile)


# to the millisecond: a javascript Date keeps no more than that
def to_ms(moment: datetime) -> datetime:
    return moment.replace(microsecond=moment.microsecond // 1000 * 1000)


# a 409 when the client sent the updated_at it loaded and the row changed since, so an edit
# from a stale page can't quietly undo another one. nothing sent skips the check
def unchanged_since(current: datetime | None, loaded: datetime | None) -> None:
    if loaded is not None and (current is None or to_ms(current) != to_ms(loaded)):
        raise HTTPException(status_code=409, detail="It changed since you loaded it, reload it")


# the personas you can chat with or manage, by name. published ones for everyone who may
# see them, drafts only for their owner, contributors and admins. no profiles here,
# GET /api/personas/{id} has the profile
@router.get("", response_model=list[PersonaRead])
async def list_personas(current_user: CurrentUser, db: DbSession) -> list[PersonaRead]:
    personas = await db.scalars(
        select(Persona).where(persona_visible_to(current_user)).order_by(Persona.name, Persona.id)
    )
    return await describe(db, current_user, list(personas))


# one persona, 404 if it doesn't exist or you can't see it
@router.get("/{persona_id}", response_model=PersonaDetail)
async def get_persona(
    persona_id: PersonaId, current_user: CurrentUser, db: DbSession
) -> PersonaDetail:
    persona = await visible_persona(db, current_user, persona_id)
    return await detail(db, current_user, persona)


# a few questions to start a chat with, written from the persona's published profile and
# summaries, which only use documents everyone who may chat with it can open. saved, so the model
# is only asked again after a republish or a tree rebuild. empty for a draft or if the model is
# unavailable: the chat page just shows none
@router.get("/{persona_id}/suggested-questions", response_model=SuggestedQuestions)
async def get_suggested_questions(
    persona_id: PersonaId,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> SuggestedQuestions:
    persona = await visible_persona(db, current_user, persona_id)
    return SuggestedQuestions(
        questions=await persona_questions.suggested_questions(db, persona, settings)
    )


# the persona's approved sources you're allowed to read, newest first. download them with
# GET /api/documents/{id}/download, which checks the same document rules again
@router.get("/{persona_id}/documents", response_model=list[DocumentRead])
async def list_persona_documents(
    persona_id: PersonaId, current_user: CurrentUser, db: DbSession
) -> list[Document]:
    await visible_persona(db, current_user, persona_id)
    docs = await db.scalars(
        select(Document)
        .options(joinedload(Document.employee))
        .where(Document.id.in_(readable_sources(current_user, persona_id)))
        .order_by(Document.uploaded_at.desc(), Document.id.desc())
    )
    return list(docs)


# ----creating, editing and deleting (the owner or an admin)----


# the contributor ids without repeats. admins (hr) can add anyone. everyone else can only add
# their own employee profile or keep the ones already on the persona, so guessing ids can't
# be used to look up other employees: any other id is a 404 like a missing one. the employees
# stay locked (FOR KEY SHARE) until commit, like the documents in readable_documents
async def allowed_contributors(
    db: DbSession, user: User, ids: list[int], persona_id: int | None = None
) -> list[int]:
    ids = sorted(set(ids))
    query = (
        select(Employee.id)
        .where(Employee.id.in_(ids))
        .with_for_update(read=True, key_share=True, of=Employee)
    )
    if not is_admin(user):
        mine = Employee.user_id == user.user_id
        if persona_id is not None:
            current = select(PersonaContributor.employee_id).where(
                PersonaContributor.persona_id == persona_id
            )
            mine = or_(mine, Employee.id.in_(current))
        query = query.where(mine)
    if set(await db.scalars(query)) != set(ids):
        raise HTTPException(status_code=404, detail="Employee not found")
    if not is_admin(user) and persona_id is not None:
        # and they can't take anyone else off it. otherwise an owner could swap the person a
        # persona is about for themselves and then approve their own drafts
        others = await db.scalars(
            select(PersonaContributor.employee_id)
            .join(Employee, Employee.id == PersonaContributor.employee_id)
            .where(
                PersonaContributor.persona_id == persona_id,
                or_(Employee.user_id.is_(None), Employee.user_id != user.user_id),
            )
        )
        if not set(others) <= set(ids):
            raise HTTPException(
                status_code=403, detail="Only an admin can remove a persona's other contributors"
            )
    return ids


# the source ids without repeats. you can only add documents you can read yourself, and one
# you can't is a 404 like a missing one, so ids can't be probed. the documents stay locked
# (FOR KEY SHARE) until commit, so one deleted at the same moment either waits for this save
# or is already gone here (a 404), instead of breaking the insert with a 500
async def readable_documents(db: DbSession, user: User, ids: list[int]) -> list[int]:
    ids = sorted(set(ids))
    found = await db.scalars(
        select(Document.id)
        .where(Document.id.in_(ids), visible_to(user))
        .with_for_update(read=True, key_share=True, of=Document)
    )
    if set(found) != set(ids):
        raise HTTPException(status_code=404, detail="Document not found")
    return ids


def check_kind(kind: str, contributor_count: int) -> None:
    if kind == PersonaKind.INDIVIDUAL and contributor_count > 1:
        raise HTTPException(status_code=422, detail="An individual persona has one contributor")


# these two change the list to `ids` (set_sources keeps the ones the editor can't read, see
# below), touching only the rows that change: rows that stay aren't deleted and added back,
# so they can't collide with a document or employee being deleted at the same moment. the
# ones added were locked by readable_documents and allowed_contributors. set_contributors
# returns the employee ids it added and removed
async def set_contributors(
    db: DbSession, persona_id: int, ids: list[int]
) -> tuple[set[int], set[int]]:
    wanted = set(ids)
    current = set(
        await db.scalars(
            select(PersonaContributor.employee_id).where(
                PersonaContributor.persona_id == persona_id
            )
        )
    )
    if current - wanted:
        await db.execute(
            delete(PersonaContributor).where(
                PersonaContributor.persona_id == persona_id,
                PersonaContributor.employee_id.in_(current - wanted),
            )
        )
    db.add_all(PersonaContributor(persona_id=persona_id, employee_id=i) for i in wanted - current)
    return wanted - current, current - wanted


# with an editor, only the sources they can read can be removed. ones they can't see stay
# (leaving out what you never saw isn't removing it), and they're never added back either, so
# one deleted by its owner in the middle of this save can't break it
async def set_sources(
    db: DbSession, persona_id: int, ids: list[int], editor: User | None = None
) -> None:
    wanted = set(ids)
    current = set(
        await db.scalars(
            select(PersonaSource.document_id).where(PersonaSource.persona_id == persona_id)
        )
    )
    gone = current - wanted
    if gone and editor is not None:
        gone = set(
            await db.scalars(select(Document.id).where(Document.id.in_(gone), visible_to(editor)))
        )
    if gone:
        await db.execute(
            delete(PersonaSource).where(
                PersonaSource.persona_id == persona_id, PersonaSource.document_id.in_(gone)
            )
        )
    db.add_all(PersonaSource(persona_id=persona_id, document_id=i) for i in wanted - current)


# a new persona, owned by you. it starts as a private draft (revision 1) that only you, the
# people it's built from and admins can see, until it's reviewed and published. Admins only:
# everyone else's persona is made from their interview (persona_builder.py).
@router.post("", response_model=PersonaDetail, status_code=201)
async def create_persona(
    body: PersonaCreate, current_user: CurrentUser, db: DbSession, rebuild_trees: RebuildTrees
) -> PersonaDetail:
    if not can_create_personas(current_user):
        raise HTTPException(
            status_code=403,
            detail="Only admins can create additional personas. "
            "Build your personal persona through your interview.",
        )
    contributors = await allowed_contributors(db, current_user, body.contributor_ids)
    sources = await readable_documents(db, current_user, body.source_ids)
    check_kind(body.kind, len(contributors))
    persona = Persona(
        name=body.name,
        kind=PersonaKind(body.kind),
        description=body.description,
        visibility=PersonaVisibility(body.visibility),
        owner_id=current_user.user_id,
    )
    db.add(persona)
    await db.flush()  # gets the id
    db.add(
        PersonaRevision(
            persona_id=persona.id,
            number=1,
            profile=body.profile,
            created_by=current_user.user_id,
        )
    )
    await set_contributors(db, persona.id, contributors)
    await set_sources(db, persona.id, sources)
    await db.commit()
    rebuild_trees([persona.id])
    return await detail(db, current_user, persona)


# changes only the fields you send. a list you send replaces the whole list, except sources
# you can't read, which stay. send updated_at too, so an edit from a stale page is a 409
@router.patch("/{persona_id}", response_model=PersonaDetail)
async def update_persona(
    persona_id: PersonaId,
    body: PersonaUpdate,
    current_user: CurrentUser,
    db: DbSession,
    rebuild_trees: RebuildTrees,
) -> PersonaDetail:
    persona = await managed_persona(db, current_user, persona_id)
    unchanged_since(persona.updated_at, body.updated_at)  # under the row lock, so it's current
    contributors = sources = None
    if body.contributor_ids is not None:
        contributors = await allowed_contributors(
            db, current_user, body.contributor_ids, persona.id
        )
    if body.source_ids is not None:
        sources = await readable_documents(db, current_user, body.source_ids)
    if contributors is None:
        count = await db.scalar(
            select(func.count()).where(PersonaContributor.persona_id == persona.id)
        )
    else:
        count = len(contributors)
    check_kind(body.kind or persona.kind, count)

    if body.name is not None:
        persona.name = body.name
    if body.kind is not None:
        persona.kind = PersonaKind(body.kind)
    if "description" in body.model_fields_set:  # sending null clears it
        persona.description = body.description
    if body.visibility is not None and body.visibility != persona.visibility:
        persona.visibility = PersonaVisibility(body.visibility)
        access_log.record(
            db,
            current_user,
            "persona.sharing",
            f"Changed {persona.name}'s visibility to {body.visibility}",
            persona_id=persona.id,
            details={"to": body.visibility},
        )
    if contributors is not None:
        added, removed = await set_contributors(db, persona.id, contributors)
        if added or removed:
            access_log.record(
                db,
                current_user,
                "persona.contributors",
                f"Changed the people {persona.name} is built from "
                f"({len(added)} added, {len(removed)} removed)",
                persona_id=persona.id,
                details={"added": sorted(added), "removed": sorted(removed)},
            )
    if sources is not None:
        await set_sources(db, persona.id, sources, editor=current_user)
    if body.model_fields_set - {"updated_at"}:
        # an empty edit changes nothing, so it shouldn't make everyone else's page stale
        persona.updated_at = later(persona.updated_at)
    # the people who'd now see the live profile must be able to open what it was built from.
    # if not (say someone was added who can't open one of its sources), nothing is saved
    if persona.published_revision_id and body.model_fields_set & {"contributor_ids", "visibility"}:
        await db.flush()  # so the check sees the new contributors
        live = await db.get(PersonaRevision, persona.published_revision_id)
        if live is not None and not await built_for_its_audience(db, persona, live):
            conflict = await audience_conflict(
                db,
                current_user,
                persona,
                live,
                "The live version uses sources some of the people who'd see it can't "
                "open, unpublish it first and generate a new draft",
            )
            await db.rollback()
            raise conflict
    await db.commit()
    # who may chat with it and what it's built from decide its tree (raptor.py)
    if body.model_fields_set & {"source_ids", "contributor_ids", "visibility"}:
        rebuild_trees([persona.id])
    return await detail(db, current_user, persona)


# deletes it with its drafts, sources and grants. one that people have chatted with can't be
# deleted, unpublish it instead: deleting would null their chats' persona_id and turn those
# chats into all-documents chats, while unpublished their next question is just a 404
@router.delete("/{persona_id}", status_code=204)
async def delete_persona(
    persona_id: PersonaId, current_user: CurrentUser, db: DbSession
) -> Response:
    persona = await managed_persona(db, current_user, persona_id, deleting=True)
    chatted = await db.scalar(select(exists().where(ChatConversation.persona_id == persona.id)))
    if chatted:
        raise HTTPException(
            status_code=409, detail="People have chatted with this persona, unpublish it instead"
        )
    await db.delete(persona)
    await db.commit()
    return Response(status_code=204)


# ----drafts and review----
# a draft is written by the owner, sent for review, approved or rejected by one of the people
# it's built from (or an admin), then published by the owner. only one version can be open
# (draft or in review) at a time, and colleagues keep chatting with the published one


async def open_revision(db: DbSession, persona_id: int) -> PersonaRevision | None:
    # locked until commit, so two clicks can't both submit or both approve the same draft
    return await db.scalar(
        select(PersonaRevision)
        .where(PersonaRevision.persona_id == persona_id, PersonaRevision.status.in_(OPEN_STATUSES))
        .with_for_update()
    )


# every version of the profile, newest first: the open draft, approved and rejected ones
# (with the reviewer's note). only for the owner, the people it's built from and admins, and
# only the versions whose sources they can all open (one added later may not)
@router.get("/{persona_id}/revisions", response_model=list[PersonaRevisionRead])
async def list_revisions(
    persona_id: PersonaId, current_user: CurrentUser, db: DbSession
) -> list[PersonaRevision]:
    persona = await visible_persona(db, current_user, persona_id)
    if not can_manage(current_user, persona) and not await can_review(db, current_user, persona):
        raise HTTPException(
            status_code=403, detail="Only the owner, its contributors and admins can see drafts"
        )
    revisions = list(
        await db.scalars(
            select(PersonaRevision)
            .where(PersonaRevision.persona_id == persona.id)
            .order_by(PersonaRevision.number.desc())
        )
    )
    ids = {d for revision in revisions for d in revision.source_document_ids}
    hidden = await cannot_open(db, ids, visible_to(current_user))
    return [r for r in revisions if not hidden & set(r.source_document_ids)]


# saves the draft's profile. starts a new version when nothing is open (for example after the
# last one was approved or rejected), so the published one never changes under an edit
@router.put("/{persona_id}/draft", response_model=PersonaRevisionRead)
async def save_draft(
    persona_id: PersonaId, body: DraftUpdate, current_user: CurrentUser, db: DbSession
) -> PersonaRevision:
    return await store_draft(db, current_user, persona_id, body)


# saves it for PUT /draft and generate. sources are the documents a generated draft was built
# from. an edit by hand keeps what its version was built from, and a new version starts from
# the newest one's, since that's the text being edited
async def store_draft(
    db: DbSession,
    current_user: User,
    persona_id: int,
    body: DraftUpdate,
    sources: list[int] | None = None,
) -> PersonaRevision:
    persona = await managed_persona(db, current_user, persona_id)
    draft = await open_revision(db, persona.id)
    if draft is not None and draft.status == PersonaReviewStatus.IN_REVIEW:
        raise HTTPException(status_code=409, detail="The draft is in review, wait for a decision")
    # the open draft is always the newest version, a new one gets the next number
    newest = draft or await db.scalar(
        select(PersonaRevision)
        .where(PersonaRevision.persona_id == persona.id)
        .order_by(PersonaRevision.number.desc())
        .limit(1)
    )
    unchanged_since(newest.updated_at if newest else None, body.updated_at)
    if draft is None:
        draft = PersonaRevision(
            persona_id=persona.id,
            number=(newest.number if newest else 0) + 1,
            profile=body.profile,
            source_document_ids=newest.source_document_ids if newest else [],
            created_by=current_user.user_id,
        )
        db.add(draft)
    else:
        draft.profile = body.profile
        draft.updated_at = later(draft.updated_at)
    if sources is not None:
        draft.source_document_ids = sources
    try:
        await db.commit()
    except IntegrityError:
        # a second draft at the same moment (one open version per persona). edits take turns
        # on the persona lock, so this is a backstop for anything adding revisions without it
        await db.rollback()
        raise HTTPException(status_code=409, detail="Someone else just started a draft") from None
    return draft


# builds the draft from the persona's approved knowledge (S4-13): its contributors' confirmed
# interviews and the indexed sources you can read. it's saved like PUT /draft, so send the
# updated_at you loaded to get a 409 if someone saved since. the evidence is read first, then
# the connection is given back while the model writes (like /api/chat does), so a slow model
# never holds a connection or a lock. saving starts a fresh transaction and checks again
@router.post("/{persona_id}/draft/generate", response_model=PersonaRevisionRead)
async def generate_draft(
    persona_id: PersonaId,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    body: DraftSubmit | None = None,
) -> PersonaRevision:
    persona = await visible_persona(db, current_user, persona_id)
    if not can_manage(current_user, persona):
        raise HTTPException(status_code=403, detail="Only the owner or an admin can do that")
    in_review = exists().where(
        PersonaRevision.persona_id == persona.id,
        PersonaRevision.status == PersonaReviewStatus.IN_REVIEW,
    )
    if await db.scalar(select(in_review)):  # checked first, so no model call is wasted
        raise HTTPException(status_code=409, detail="The draft is in review, wait for a decision")
    gathered = await persona_draft.gather(db, persona, settings)
    # done reading: give the connection back before the model call. current_user keeps its
    # loaded fields, and store_draft loads the persona again under its lock
    await db.close()
    profile, sources = await persona_draft.write(gathered, settings)
    try:
        draft = DraftUpdate(profile=profile, updated_at=body.updated_at if body else None)
    except ValidationError as error:  # longer than a profile can be
        raise HTTPException(status_code=502, detail="The draft came out too long") from error
    return await store_draft(db, current_user, persona_id, draft, sources)


# sends the draft for review. with the draft's updated_at it's a 409 if someone saved over
# it since you read it, so you never send text you haven't seen
@router.post("/{persona_id}/draft/submit", response_model=PersonaRevisionRead)
async def submit_draft(
    persona_id: PersonaId,
    current_user: CurrentUser,
    db: DbSession,
    body: DraftSubmit | None = None,
) -> PersonaRevision:
    persona = await managed_persona(db, current_user, persona_id)
    draft = await open_revision(db, persona.id)
    if draft is None:
        raise HTTPException(status_code=409, detail="There's no draft to send for review")
    if draft.status == PersonaReviewStatus.IN_REVIEW:
        raise HTTPException(status_code=409, detail="The draft is in review, wait for a decision")
    unchanged_since(draft.updated_at, body.updated_at if body else None)
    if not draft.profile.strip():
        raise HTTPException(
            status_code=422, detail="Write the profile before sending it for review"
        )
    draft.status, draft.submitted_at = PersonaReviewStatus.IN_REVIEW, datetime.now(UTC)
    draft.updated_at = later(draft.updated_at)
    await db.commit()
    return draft


# approves or rejects the draft that's in review, if it's still the version the reviewer read:
# the same number, and not changed since (a draft keeps its number while it's edited, and
# sending it for review changes its updated_at). otherwise a click from a stale page could
# sign off text they never saw
async def decide(
    db: DbSession,
    user: User,
    persona_id: int,
    seen: ApproveRequest | RejectRequest,
    status: PersonaReviewStatus,
    rebuild: "Rebuild",
) -> PersonaRevision:
    persona = await reviewing_persona(db, user, persona_id)
    draft = await open_revision(db, persona.id)
    if draft is None or draft.status != PersonaReviewStatus.IN_REVIEW:
        raise HTTPException(status_code=409, detail="Nothing is waiting for review")
    if draft.number != seen.number:
        raise HTTPException(
            status_code=409, detail="That version isn't the one in review, reload it"
        )
    unchanged_since(draft.updated_at, seen.updated_at)
    # nobody signs off text built from a document they can't open (GET /revisions hides it too)
    built_from = set(draft.source_document_ids)
    if await cannot_open(db, built_from, visible_to(user)):
        raise HTTPException(
            status_code=403,
            detail="It's built from sources you can't open, someone else must review it",
        )
    draft.status, draft.reviewed_by, draft.reviewed_at = status, user.user_id, datetime.now(UTC)
    draft.review_note, draft.updated_at = seen.note, later(draft.updated_at)
    # interviews that waited for this decision can go into a new draft now
    resumed = await persona_builder.resume_deferred(db, persona.id)
    await db.commit()
    rebuild(resumed)
    return draft


# queues the persona builds for interviews that waited on a review (see persona_builder)
class Rebuild:
    def __init__(
        self,
        background_tasks: BackgroundTasks,
        settings: Annotated[Settings, Depends(get_settings)],
        sessions: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
    ) -> None:
        self.tasks, self.settings, self.sessions = background_tasks, settings, sessions

    def __call__(self, interview_ids: list[uuid.UUID]) -> None:
        for interview_id in interview_ids:
            self.tasks.add_task(persona_builder.build, interview_id, self.settings, self.sessions)


# the note is optional, the version (number and updated_at) isn't
@router.post("/{persona_id}/draft/approve", response_model=PersonaRevisionRead)
async def approve_draft(
    persona_id: PersonaId,
    body: ApproveRequest,
    current_user: CurrentUser,
    db: DbSession,
    rebuild: Annotated[Rebuild, Depends()],
) -> PersonaRevision:
    return await decide(db, current_user, persona_id, body, PersonaReviewStatus.APPROVED, rebuild)


@router.post("/{persona_id}/draft/reject", response_model=PersonaRevisionRead)
async def reject_draft(
    persona_id: PersonaId,
    body: RejectRequest,
    current_user: CurrentUser,
    db: DbSession,
    rebuild: Annotated[Rebuild, Depends()],
) -> PersonaRevision:
    return await decide(db, current_user, persona_id, body, PersonaReviewStatus.REJECTED, rebuild)


# ----publishing (the owner or an admin)----


# makes the newest approved version the one colleagues chat with
@router.post("/{persona_id}/publish", response_model=PersonaDetail)
async def publish_persona(
    persona_id: PersonaId, current_user: CurrentUser, db: DbSession
) -> PersonaDetail:
    persona = await managed_persona(db, current_user, persona_id)
    latest = await db.scalar(
        select(PersonaRevision)
        .where(
            PersonaRevision.persona_id == persona.id,
            PersonaRevision.status == PersonaReviewStatus.APPROVED,
        )
        .order_by(PersonaRevision.number.desc())
        .limit(1)
    )
    if latest is None:
        raise HTTPException(status_code=409, detail="Nothing has been approved yet")
    # a paused persona can be published again as it is, once its audience can open its sources
    if latest.id == persona.published_revision_id and persona.paused_at is None:
        raise HTTPException(status_code=409, detail="The newest approved version is already live")
    # everyone who'd see it must be able to open what it was built from: the audience may have
    # grown since it was generated (it went public, or someone was added)
    if not await built_for_its_audience(db, persona, latest):
        raise await audience_conflict(
            db,
            current_user,
            persona,
            latest,
            "It uses sources some of the people who can see the persona can't open, "
            "generate a new draft and send it for review",
        )
    # whoever approved it must still be allowed to review it now. if the contributors changed
    # since (say an admin added the person it's about), or the approver lost their admin role
    # or their account, it needs a new sign-off
    approver = await db.get(User, latest.reviewed_by) if latest.reviewed_by else None
    if approver is None or not await can_review(db, approver, persona):
        raise HTTPException(
            status_code=409,
            detail="Whoever approved it can't review it anymore, save a new draft and send it "
            "for review",
        )
    persona.published_revision_id, persona.published_at = latest.id, datetime.now(UTC)
    persona.updated_at = later(persona.updated_at)
    unpause(db, current_user, persona)
    await db.commit()
    return await detail(db, current_user, persona)


# a persona that just passed the audience check (built_for_its_audience) answers again
def unpause(db: DbSession, user: User, persona: Persona) -> None:
    if persona.paused_at is None:
        return
    persona.paused_at = None
    access_log.record(
        db,
        user,
        "persona.resumed",
        f"{persona.name} is answering again",
        persona_id=persona.id,
    )


# takes it down: back to a draft only its owner, contributors and admins see. nothing is lost,
# publishing again brings back the newest approved version
@router.post("/{persona_id}/unpublish", response_model=PersonaDetail)
async def unpublish_persona(
    persona_id: PersonaId, current_user: CurrentUser, db: DbSession
) -> PersonaDetail:
    persona = await managed_persona(db, current_user, persona_id)
    if persona.published_at is None:
        raise HTTPException(status_code=409, detail="This persona isn't published")
    persona.published_revision_id = persona.published_at = persona.paused_at = None
    persona.updated_at = later(persona.updated_at)
    await db.commit()
    return await detail(db, current_user, persona)


# ----availability and sharing (the owner, the people it's built from, or an admin)----
# private: only the owner, contributors and admins. named: those and the colleagues granted it.
# everyone: every signed-in colleague. none of these opens the documents behind the persona


# who can consult it now. 403 unless you may share it
@router.get("/{persona_id}/sharing", response_model=SharingRead)
async def get_sharing(
    persona_id: PersonaId, current_user: CurrentUser, db: DbSession
) -> SharingRead:
    persona = await visible_persona(db, current_user, persona_id)
    if not await can_share(db, current_user, persona):
        raise HTTPException(
            status_code=403,
            detail="Only its owner, the people it's built from and admins can share it",
        )
    return await sharing_of(db, persona)


# changes who can consult it, without publishing anything new. a 409 if someone it would be
# shared with can't open a source of the live version: for an admin the 409 lists what's
# missing (persona_access.audience_conflict), and the admin page grants it and shares in one
# step (POST /api/admin/personas/{id}/grant-sources)
@router.put("/{persona_id}/sharing", response_model=SharingRead)
async def update_sharing(
    persona_id: PersonaId,
    body: SharingUpdate,
    current_user: CurrentUser,
    db: DbSession,
    rebuild_trees: RebuildTrees,
) -> SharingRead:
    persona = await sharing_persona(db, current_user, persona_id)
    await apply_sharing(db, current_user, persona, body)
    await db.flush()
    if persona.published_revision_id is not None:
        live = await db.get(PersonaRevision, persona.published_revision_id)
        if live is not None and not await built_for_its_audience(db, persona, live):
            raise await audience_conflict(
                db,
                current_user,
                persona,
                live,
                "The persona uses sources its new audience cannot open. "
                "Grant source access before changing sharing.",
            )
        unpause(db, current_user, persona)
    persona.updated_at = later(persona.updated_at)
    await db.commit()
    rebuild_trees([persona.id])
    return await sharing_of(db, persona)


# the Sharing step's button: approves the open draft (yours to sign off, so this is the review),
# publishes it and sets who can consult it, in one go. with no draft open it publishes the
# newest approved version if it isn't live yet, and only the sharing changes otherwise. a 409
# while a version is in review (decide that first) or when there's nothing to publish
@router.post("/{persona_id}/make-available", response_model=PersonaDetail)
async def make_available(
    persona_id: PersonaId,
    body: SharingUpdate,
    current_user: CurrentUser,
    db: DbSession,
    rebuild: Annotated[Rebuild, Depends()],
    rebuild_trees: RebuildTrees,
) -> PersonaDetail:
    persona = await sharing_persona(db, current_user, persona_id)
    draft = await open_revision(db, persona.id)
    resumed: list[uuid.UUID] = []
    if draft is not None and draft.status == PersonaReviewStatus.IN_REVIEW:
        raise HTTPException(
            status_code=409,
            detail="A version of this persona is in review, approve or reject it first",
        )
    if draft is not None:
        if not draft.profile.strip():
            raise HTTPException(status_code=409, detail="The persona has no profile yet")
        if not await can_review(db, current_user, persona):
            raise HTTPException(
                status_code=403,
                detail="Someone it's built from or an admin has to sign this version off",
            )
        sources = set(draft.source_document_ids)
        if await cannot_open(db, sources, visible_to(current_user)):
            raise HTTPException(
                403, "You cannot review a profile built from sources you cannot open"
            )
        now = datetime.now(UTC)
        draft.status, draft.submitted_at = PersonaReviewStatus.APPROVED, now
        draft.reviewed_by, draft.reviewed_at = current_user.user_id, now
        draft.updated_at = later(draft.updated_at)
        latest = draft
        await db.flush()
        resumed = await persona_builder.resume_deferred(db, persona.id)
    else:
        latest = await db.scalar(
            select(PersonaRevision)
            .where(
                PersonaRevision.persona_id == persona.id,
                PersonaRevision.status == PersonaReviewStatus.APPROVED,
            )
            .order_by(PersonaRevision.number.desc())
            .limit(1)
        )
        if latest is None:
            raise HTTPException(status_code=409, detail="There's nothing to make available yet")
    await apply_sharing(db, current_user, persona, body)
    await db.flush()
    if not await built_for_its_audience(db, persona, latest):
        raise await audience_conflict(
            db,
            current_user,
            persona,
            latest,
            "The persona uses sources its audience cannot open. "
            "Grant source access before making it available.",
        )
    if latest.id != persona.published_revision_id:
        persona.published_revision_id, persona.published_at = latest.id, datetime.now(UTC)
    unpause(db, current_user, persona)
    persona.updated_at = later(persona.updated_at)
    await db.commit()
    rebuild(resumed)
    rebuild_trees([persona.id])
    return await detail(db, current_user, persona)
