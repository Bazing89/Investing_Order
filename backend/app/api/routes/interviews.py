import io
import logging
import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from fastapi.concurrency import run_in_threadpool
from langchain_core.embeddings import Embeddings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import CurrentUser, DbSession, RebuildTrees, get_embeddings
from app.api.routes.documents import (
    _ingest_in_background,
    _target_employee,
    remove_stored_document,
)
from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.models import Document, Employee, Interview, InterviewPersonaTarget, InterviewStatus, User
from app.schemas import (
    InterviewDetail,
    InterviewList,
    InterviewProfile,
    InterviewProfileUpdate,
    InterviewStart,
    InterviewTurn,
)
from app.schemas.knowledge_assessment import AssessmentRequest
from app.schemas.schemas import InterviewAnswer, InterviewQuestionVersion, TranscriptConfirmation
from app.services import coverage_jobs, interview_agent, persona_builder, storage
from app.services.ingestion import register
from app.services.InterviewStorage import interviews
from app.services.InterviewStorage.topics import ROLE_TOPICS
from app.services.roles import is_admin

LOG = logging.getLogger(__name__)
router = APIRouter(prefix="/interviews", tags=["interviews"])


# start your interview, it begins in_progress on the first topic. it's linked to your
# employee profile (made now if you don't have one), the one your documents go on.
# full_name renames that profile (the form starts from your signup name). a name another
# employee already has is a 409, so the table never holds two people of one name.
# one unfinished interview at a time: 409 with its id while one is in progress or awaiting
# confirmation; once confirmed you can start another.
@router.post("", response_model=InterviewDetail, status_code=201)
async def start_interview(
    body: InterviewStart,
    current_user: CurrentUser,
    db: DbSession,
) -> Interview:
    # a role persona is only built for one of the roles offered (GET /topics), so a made-up
    # role can't be used to join some other persona
    if body.persona_target == InterviewPersonaTarget.ROLE and body.role not in ROLE_TOPICS:
        raise HTTPException(422, "Pick one of the listed roles to build its role persona")
    if body.persona_target == InterviewPersonaTarget.ROLE and not is_admin(current_user):
        raise HTTPException(
            403, "Only admins can build role personas. Choose your personal persona"
        )
    employee = await _target_employee(db, current_user, None)
    if body.full_name is not None:
        try:
            await register.name_employee(db, employee, body.full_name)
        except register.NameTakenError as error:
            raise HTTPException(409, str(error)) from None
    return await interviews.start(db, current_user, employee, body)


# your interviews, most recently active first. ?status=in_progress lists the ones to resume.
# ?scope=all lists everyone's, admins only (403 otherwise), so HR can see who finished
@router.get("", response_model=InterviewList)
async def list_interviews(
    current_user: CurrentUser,
    db: DbSession,
    status: InterviewStatus | None = None,
    scope: Literal["own", "all"] = "own",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InterviewList:
    if scope == "all" and not is_admin(current_user):
        raise HTTPException(403, "Only admins can list everyone's interviews")
    items = await interviews.list_interviews(
        db, current_user, status, limit, everyone=scope == "all", offset=offset
    )
    return InterviewList.model_validate({"items": items}, from_attributes=True)


def _profile(user: User, employee: Employee | None) -> InterviewProfile:
    # a profile made on a first upload with no signup name is named after the email,
    # which isn't a name to show back
    name = employee.full_name if employee and "@" not in employee.full_name else None
    return InterviewProfile(
        full_name=name or user.name or "",
        title=employee.title if employee else None,
        discipline=employee.discipline if employee else None,
        office=employee.office if employee else None,
    )


# the name, job title, discipline and office the setup form shows. above /{interview_id}
# so "profile" isn't read as an id. with no employee profile yet: your signup name, no rest
@router.get("/profile", response_model=InterviewProfile)
async def get_profile(current_user: CurrentUser, db: DbSession) -> InterviewProfile:
    employee = await db.scalar(select(Employee).where(Employee.user_id == current_user.user_id))
    return _profile(current_user, employee)


# saves the name, job title, discipline and office on your employee profile (made now if
# you don't have one), so the form remembers them. the name is checked even when unchanged,
# so a profile made here can't copy someone else's name: 409 if another employee has it,
# nothing saved
@router.put("/profile", response_model=InterviewProfile)
async def update_profile(
    body: InterviewProfileUpdate, current_user: CurrentUser, db: DbSession
) -> InterviewProfile:
    employee = await _target_employee(db, current_user, None)
    try:
        await register.name_employee(db, employee, body.full_name or employee.full_name)
    except register.NameTakenError as error:
        raise HTTPException(409, str(error)) from None
    if body.title is not None:
        employee.title = body.title
    if body.office is not None:
        employee.office = body.office
    if body.discipline is not None:
        # typed by the person. a persona profile uploaded later still replaces it, like the
        # other fields (ingestion/employee.update_employee)
        employee.discipline = body.discipline
        employee.discipline_status = "complete"
        employee.discipline_model = "user"
        employee.discipline_error = None
    await db.commit()
    return _profile(current_user, employee)


# the roles and the topics an interview covers for each. above /{interview_id} so
# "topics" isn't read as an id
@router.get("/topics")
async def role_topics(current_user: CurrentUser) -> list[dict]:
    return [{"role": role, "topics": topics} for role, topics in ROLE_TOPICS.items()]


# load one interview with its turns and progress, 404 if it isn't yours.
# admins can load anyone's to review it
@router.get("/{interview_id}", response_model=InterviewDetail)
async def get_interview(
    interview_id: uuid.UUID, current_user: CurrentUser, db: DbSession
) -> Interview:
    return await interviews.get(db, current_user, interview_id, admin_can_read=True)


# continue: save one question/answer, 409 once the interview is completed, 404 once deleted
@router.post("/{interview_id}/turns", response_model=InterviewDetail)
async def add_turn(
    interview_id: uuid.UUID, body: InterviewTurn, current_user: CurrentUser, db: DbSession
) -> Interview:
    return await interviews.append_turn(db, current_user, interview_id, body)


# answer the agent's next_question. it saves the turn and asks the next question, or completes
# the interview with its summary once the topics are covered or a limit is reached
@router.post("/{interview_id}/answer", response_model=InterviewDetail)
async def answer_question(
    interview_id: uuid.UUID,
    body: InterviewAnswer,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Interview:
    interview = await interviews.get(db, current_user, interview_id, lock=True)
    if not interview.next_question:
        raise HTTPException(409, "This interview has no question to answer")
    # also catches a double-submit: the first one already saved its turn
    if interview.status == InterviewStatus.COMPLETED or body.turn != len(interview.turns):
        raise HTTPException(409, "That question was already answered, reload the interview")
    if body.question is not None and body.question != interview.next_question:
        raise HTTPException(409, "The question changed, reload the interview")
    if interview.turns and not await interview_agent.started(db, interview_id):
        raise HTTPException(409, "This interview is answered through /turns")
    await interview_agent.answer(db, interview, body.answer, settings)
    if interview.status == InterviewStatus.COMPLETED:
        await _queue_review(db, current_user, interview_id, settings)
    return await interviews.get(db, current_user, interview_id)


@router.post("/{interview_id}/regenerate", response_model=InterviewDetail)
async def regenerate_question(
    interview_id: uuid.UUID,
    body: InterviewQuestionVersion,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Interview:
    interview = await interviews.get(db, current_user, interview_id, lock=True)
    if (
        interview.status != InterviewStatus.IN_PROGRESS
        or interview.answer_mode == "manual"
        or len(interview.turns) != body.turn
        or interview.next_question != body.question
    ):
        raise HTTPException(409, "The interview has changed, reload the current question")
    await interview_agent.regenerate(db, interview, settings)
    return await interviews.get(db, current_user, interview_id)


# finish the interview, early or not. the agent summarizes what it covered.
# calling it again returns the same result
@router.post("/{interview_id}/complete", response_model=InterviewDetail)
async def complete_interview(
    interview_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Interview:
    await interview_agent.finish(db, current_user, interview_id, settings)
    interview = await interviews.complete(db, current_user, interview_id)
    await _queue_review(db, current_user, interview_id, settings)
    return interview


async def _queue_review(db, user, interview_id, settings):
    # The interview is already saved. A scheduling outage must not lose that success;
    # the status endpoint and periodic worker reconciliation also repair missing jobs.
    try:
        async with db.begin_nested():
            await coverage_jobs.ensure(db, user, AssessmentRequest(
                contribution=True, interview_id=interview_id, combined=True
            ), settings)
        await db.commit()
    except Exception:
        LOG.warning("Could not schedule interview assessment", exc_info=True)


@router.post("/{interview_id}/confirm", response_model=InterviewDetail)
async def confirm_transcript(
    interview_id: uuid.UUID,
    body: TranscriptConfirmation,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    sessions: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
    embeddings: Annotated[Embeddings | None, Depends(get_embeddings)],
    background_tasks: BackgroundTasks,
) -> Interview:
    interview = await interviews.get(db, current_user, interview_id, lock=True)
    if interview.status != InterviewStatus.COMPLETED:
        raise HTTPException(409, "Finish the interview before confirming it")
    if [a.id for a in body.answers] != [turn.id for turn in interview.turns]:
        raise HTTPException(422, "Include every answer in interview order")
    if interview.confirmed_at:
        if [turn.answer for turn in interview.turns] != [answer.answer for answer in body.answers]:
            raise HTTPException(409, "The confirmed answers are final")
        if interview.document_id:
            return interview
        # the transcript was deleted from documents, rebuild it from the confirmed answers

    # the transcript goes on the profile the interview is linked to. old interviews from before
    # the link (or whose profile was deleted) fall back to your own profile and get linked to it
    employee = await db.get(Employee, interview.employee_id) if interview.employee_id else None
    if employee is None:
        employee = await _target_employee(db, current_user, None)
        interview.employee_id = employee.id
    lines = [f"# {' '.join((interview.subject or 'Interview').split())}", ""]
    for turn, reviewed in zip(interview.turns, body.answers, strict=True):
        turn.answer = reviewed.answer
        lines.extend([f"## {' '.join(turn.question.split())}", "", turn.answer, ""])
    content = "\n".join(lines).encode()
    folder = settings.storage_path / "uploads" / str(employee.id)
    stored = await run_in_threadpool(storage.save, io.BytesIO(content), folder, ".md", len(content))
    try:
        document = Document(
            employee=employee,
            uploaded_by=current_user.user_id,
            filename=f"interview-{interview_id}.md",
            title=interview.subject or "Interview",
            source_system="interview",
            doc_type="interview",
            # Independently removable transcripts may have identical bytes. The sha256
            # column is the upload deduplication key, so store their checksum as metadata.
            metadata_={"interview_id": str(interview_id), "sha256": stored.sha256},
            raw_path=stored.path.relative_to(settings.storage_path).as_posix(),
        )
        db.add(document)
        await db.flush()
        interview.document_id = document.id
        interview.updated_at = datetime.now(UTC)
        interview.confirmed_at = interview.confirmed_at or interview.updated_at
        # the transcript goes into the persona chosen at setup, see services/persona_builder
        interview.persona_status, interview.persona_error = "building", None
        await db.commit()
    except BaseException:
        await db.rollback()
        await run_in_threadpool(storage.delete, stored.path)
        raise
    await _queue_review(db, current_user, interview_id, settings)
    # the persona first: it's what the interviewee waits for in the next steps
    background_tasks.add_task(persona_builder.build, interview_id, settings, sessions)
    background_tasks.add_task(_ingest_in_background, document.id, settings, sessions, embeddings)
    return interview


# builds the confirmed transcript into its persona again, after a failure or while it waits on
# a review. 409 while it's building or once it's in a draft
@router.post("/{interview_id}/persona/retry", response_model=InterviewDetail, status_code=202)
async def retry_persona(
    interview_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    sessions: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
    background_tasks: BackgroundTasks,
) -> Interview:
    interview = await interviews.get(db, current_user, interview_id, lock=True)
    if not interview.confirmed_at:
        raise HTTPException(409, "Confirm the transcript before building the persona")
    # a drafted interview whose persona was deleted since can be built again
    drafted = interview.persona_status == "drafted" and interview.persona_id is not None
    if interview.persona_status == "building" or drafted:
        raise HTTPException(409, "The persona doesn't need building again")
    interview.persona_status, interview.persona_error = "building", None
    await db.commit()
    background_tasks.add_task(persona_builder.build, interview_id, settings, sessions)
    return await interviews.get(db, current_user, interview_id)


@router.post("/{interview_id}/retry", status_code=202)
async def retry_processing(
    interview_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    sessions: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
    embeddings: Annotated[Embeddings | None, Depends(get_embeddings)],
    background_tasks: BackgroundTasks,
) -> dict[str, int]:
    interview = await interviews.own_interview(db, current_user, interview_id)
    if not interview.document_id:
        raise HTTPException(409, "No confirmed document to process")
    doc = await db.get(Document, interview.document_id)
    if doc is None or doc.status == "indexed":
        raise HTTPException(409, "This transcript does not need processing")
    background_tasks.add_task(_ingest_in_background, doc.id, settings, sessions, embeddings)
    return {"document_id": doc.id}


# delete one of your interviews (in progress or completed), 404 if it isn't yours. its
# transcript goes too, and the RAPTOR trees of personas built from it are rebuilt after
@router.delete("/{interview_id}", status_code=204)
async def delete_interview(
    interview_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    rebuild_trees: RebuildTrees,
) -> Response:
    interview = await interviews.get(db, current_user, interview_id, lock=True)
    personas = []
    if interview.document_id:
        doc = await db.get(Document, interview.document_id, with_for_update=True)
        if doc is not None:
            personas = await remove_stored_document(db, doc, settings, current_user)
    await interview_agent.forget(db, interview_id)
    await interviews.delete(db, current_user, interview_id)
    rebuild_trees(personas)
    return Response(status_code=204)
