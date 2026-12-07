"""Builds a persona from a confirmed interview. Confirming the transcript queues build() in the
background: it finds the persona the interviewee chose at setup (their own, or the shared one
for their role) or creates it, adds them as a contributor and the transcript as a source, and
writes the interview into the persona's draft profile.

The draft is never published from here. The interviewee makes it available from the Sharing
step (POST /api/personas/{id}/make-available), or it goes through the usual review.

A persona has at most one open version. If that version is in review, the build waits
(persona_status "deferred") and runs again once the review is decided.
"""

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.models import (
    Document,
    Employee,
    Interview,
    InterviewPersonaTarget,
    Persona,
    PersonaContributor,
    PersonaKind,
    PersonaReviewStatus,
    PersonaRevision,
    PersonaSource,
    PersonaVisibility,
    User,
)
from app.services import llm, raptor
from app.services.InterviewStorage.topics import ROLE_TOPICS
from app.services.persona_access import built_for_its_audience, later
from app.services.persona_import import link_employee_documents
from app.services.roles import is_admin

LOG = logging.getLogger(__name__)

PROFILE_LIMIT = 50_000  # the most a profile can hold (schemas.Profile)
NAME_LIMIT = 200
OPEN_STATUSES = [PersonaReviewStatus.DRAFT, PersonaReviewStatus.IN_REVIEW]

PROFILE = """You maintain the profile of a knowledge persona at Langan, an engineering firm. \
Colleagues chat with the persona to learn from {who}. The profile tells the persona who it \
represents and what they know.

Rewrite the current profile so it also includes what the new interview captured. Keep \
everything from the current profile, merge what overlaps, and use only what interviewees \
said: the interviewer's questions are not knowledge. Be concrete: name the projects, methods, \
decisions and the reasons behind them.

Write Markdown with exactly these sections:
## Who this is
## Expertise
## Key knowledge
## Lessons learned
## Gaps
Stay under 1500 words. Reply with the profile only."""


class BuildError(Exception):
    """A build that can't go ahead. The message is shown to the interviewee."""


async def build(interview_id: uuid.UUID, settings: Settings, sessions: async_sessionmaker) -> None:
    """Builds the interview into its persona, in a session of its own. Never raises: a failure
    is saved on the interview (persona_status "failed") so it can be retried."""
    async with sessions() as db:
        try:
            await _build(db, interview_id, settings)
            document_id = await db.scalar(
                select(Interview.document_id).where(Interview.interview_id == interview_id)
            )
            if document_id is not None:
                await raptor.rebuild_for_document(document_id, settings, sessions)
            return
        except BuildError as error:
            message = str(error)
        except Exception:
            LOG.exception("Could not build the persona for interview %s", interview_id)
            message = "The persona couldn't be built, try again"
        await db.rollback()
        try:
            await db.execute(
                update(Interview)
                .where(Interview.interview_id == interview_id)
                .values(persona_status="failed", persona_error=message)
            )
            await db.commit()
        except Exception:
            LOG.exception("Could not save the persona failure for interview %s", interview_id)


async def resume_deferred(db: AsyncSession, persona_id: int) -> list[uuid.UUID]:
    """Marks the interviews waiting on this persona's review as building again, in the
    caller's transaction. Queue build() for each id once that commits."""
    ids = await db.scalars(
        update(Interview)
        .where(Interview.persona_id == persona_id, Interview.persona_status == "deferred")
        .values(persona_status="building", persona_error=None)
        .returning(Interview.interview_id)
    )
    return list(ids)


async def _build(db: AsyncSession, interview_id: uuid.UUID, settings: Settings) -> None:
    # locked until commit, so a double confirm or a retry can't build the same interview twice
    # at once, and the transcript can't be deleted halfway through
    interview = await db.scalar(
        select(Interview)
        .where(Interview.interview_id == interview_id)
        .options(selectinload(Interview.turns))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if interview is None or interview.confirmed_at is None:
        return  # deleted since, or never confirmed: nothing to build
    if interview.document_id is None or await db.get(Document, interview.document_id) is None:
        raise BuildError("The transcript was removed, rebuild it from the processing step")
    employee = await db.get(Employee, interview.employee_id) if interview.employee_id else None
    if employee is None:
        raise BuildError("The interview isn't linked to an employee profile")

    # already in a draft (the transcript was rebuilt, say): just link the new document,
    # writing the same answers into the profile again would repeat them
    already = interview.persona_status == "drafted" and interview.persona_id is not None
    persona = await _target(db, interview, employee)
    await _link(db, persona.id, employee.id, interview.document_id)
    if persona.kind == PersonaKind.INDIVIDUAL:
        await link_employee_documents(db, persona.id, employee.id)
    if persona.published_revision_id is not None:
        live = await db.get(PersonaRevision, persona.published_revision_id)
        if live is not None and not await built_for_its_audience(db, persona, live):
            raise BuildError(
                "The live persona uses sources its contributors cannot open. "
                "Grant source access before retrying the build"
            )
    interview.persona_id = persona.id

    draft = await db.scalar(
        select(PersonaRevision)
        .where(PersonaRevision.persona_id == persona.id, PersonaRevision.status.in_(OPEN_STATUSES))
        .with_for_update()
    )
    if draft is not None and draft.status == PersonaReviewStatus.IN_REVIEW:
        interview.persona_status, interview.persona_error = "deferred", None
        await db.commit()
        return

    if not already:
        previous = draft if draft is not None else await _latest_profile(db, persona.id)
        base = previous.profile if previous is not None else ""
        sources = sorted(
            {
                *(previous.source_document_ids if previous else []),
                interview.document_id,
            }
        )
        profile = await _write(settings, persona, base, interview, employee)
        if draft is None:
            newest = await db.scalar(
                select(func.max(PersonaRevision.number)).where(
                    PersonaRevision.persona_id == persona.id
                )
            )
            db.add(
                PersonaRevision(
                    persona_id=persona.id,
                    number=(newest or 0) + 1,
                    profile=profile,
                    source_document_ids=sources,
                    created_by=interview.user_id,
                )
            )
        else:
            draft.profile, draft.updated_at = profile, later(draft.updated_at)
            draft.source_document_ids = sources
        persona.updated_at = later(persona.updated_at)
    interview.persona_status, interview.persona_error = "drafted", None
    await db.commit()


async def _target(db: AsyncSession, interview: Interview, employee: Employee) -> Persona:
    """The persona the interview goes into, made if it doesn't exist yet, locked until commit.
    An advisory lock on what it's looked up by makes two builds at once take turns, so they
    can't both create it."""
    if interview.persona_target == InterviewPersonaTarget.ROLE:
        # only the roles offered at setup, and only the persona made for that role (role_key).
        # matching on the name would let anyone join, and then share, any team persona
        role = interview.role
        if role not in ROLE_TOPICS:
            raise BuildError("The interview's role has no role persona")
        await _advisory_lock(db, f"persona:role:{role}")
        persona = await db.scalar(
            select(Persona)
            .where(Persona.kind == PersonaKind.TEAM, Persona.role_key == role)
            .with_for_update(key_share=True)
        )
        if persona is None:
            user = await db.get(User, interview.user_id)
            if user is None or not is_admin(user):
                raise BuildError(
                    "Only admins can create role personas. Choose your personal persona"
                )
            # nobody owns a role persona: admins manage it, the people interviewed for the role
            # are its contributors and can share it
            persona = Persona(
                name=role[:NAME_LIMIT],
                kind=PersonaKind.TEAM,
                description=f"Shared knowledge from {role} interviews.",
                visibility=PersonaVisibility.PRIVATE,
                owner_id=None,
                role_key=role,
            )
            db.add(persona)
            await db.flush()
        return persona

    await _advisory_lock(db, f"persona:individual:{employee.id}")
    contributor = exists().where(
        PersonaContributor.persona_id == Persona.id,
        PersonaContributor.employee_id == employee.id,
    )
    user = await db.get(User, interview.user_id)
    # An owner may have removed their contributor link. Reuse that personal persona, but
    # never mistake one of an admin's imported personas for the admin's own knowledge.
    other_contributor = exists().where(
        PersonaContributor.persona_id == Persona.id,
        PersonaContributor.employee_id != employee.id,
    )
    own = (
        (Persona.owner_id == employee.user_id) & ~other_contributor
        if employee.user_id and user is not None and not is_admin(user)
        else False
    )
    persona = await db.scalar(
        select(Persona)
        .where(Persona.kind == PersonaKind.INDIVIDUAL, or_(contributor, own))
        # their own over one someone else set up about them
        .order_by((Persona.owner_id == employee.user_id).desc().nulls_last(), Persona.id)
        .limit(1)
        .with_for_update(key_share=True, of=Persona)
    )
    if persona is None:
        if (
            user is not None
            and not is_admin(user)
            and await db.scalar(select(Persona.id).where(Persona.owner_id == user.user_id).limit(1))
        ):
            raise BuildError("You already have a persona. Only admins can create multiple personas")
        role = " ".join((interview.role or "").split())
        persona = Persona(
            name=employee.full_name[:NAME_LIMIT],
            kind=PersonaKind.INDIVIDUAL,
            description=f"{role} knowledge from {employee.full_name}."[:2000] if role else None,
            visibility=PersonaVisibility.PRIVATE,
            owner_id=employee.user_id or interview.user_id,
        )
        db.add(persona)
        await db.flush()
    return persona


async def _advisory_lock(db: AsyncSession, key: str) -> None:
    await db.execute(select(func.pg_advisory_xact_lock(func.hashtext(key))))


async def _link(db: AsyncSession, persona_id: int, employee_id: int, document_id: int) -> None:
    await db.execute(
        insert(PersonaContributor)
        .values(persona_id=persona_id, employee_id=employee_id)
        .on_conflict_do_nothing()
    )
    await db.execute(
        insert(PersonaSource)
        .values(persona_id=persona_id, document_id=document_id)
        .on_conflict_do_nothing()
    )


async def _latest_profile(db: AsyncSession, persona_id: int) -> PersonaRevision | None:
    """The newest approved profile, the one a new draft starts from."""
    profile = await db.scalar(
        select(PersonaRevision)
        .where(
            PersonaRevision.persona_id == persona_id,
            PersonaRevision.status == PersonaReviewStatus.APPROVED,
        )
        .order_by(PersonaRevision.number.desc())
        .limit(1)
    )
    return profile


def _interview_text(interview: Interview, employee: Employee) -> str:
    who = employee.full_name + (f", {interview.role}" if interview.role else "")
    turns = "\n\n".join(f"Q: {t.question}\nA: {t.answer}" for t in interview.turns)
    lines = [f"Interviewee: {who}", "", turns or "(no answers)"]
    if interview.summary:
        lines += ["", "Interviewer's summary:"]
        for topic in interview.summary:
            captured = "; ".join(topic.get("captured") or []) or "nothing"
            gaps = "; ".join(topic.get("gaps") or []) or "none"
            lines.append(f"- {topic.get('topic')}: captured {captured}. Missing: {gaps}")
    return "\n".join(lines)


async def _write(
    settings: Settings, persona: Persona, base: str, interview: Interview, employee: Employee
) -> str:
    """The profile with the interview merged in by the model. Without a model (not set up, or
    the call failed) the interview is appended to it as it is, so the build still succeeds."""
    if persona.kind == PersonaKind.TEAM:
        who = f"the {persona.name} employees who were interviewed"
    else:
        who = employee.full_name + (f", {interview.role}" if interview.role else "")
    try:
        model = llm.chat_model(settings)
        reply = await model.ainvoke(
            [
                ("system", PROFILE.format(who=who)),
                (
                    "human",
                    f"Current profile:\n{base.strip() or '(empty, this is the first interview)'}"
                    f"\n\nNew interview:\n{_interview_text(interview, employee)}",
                ),
            ]
        )
        text = reply.content.strip() if isinstance(reply.content, str) else ""
        if text:
            return text[:PROFILE_LIMIT]
        LOG.warning("The model wrote an empty profile for interview %s", interview.interview_id)
    except Exception:
        LOG.warning(
            "Writing the profile with the model failed for interview %s, appending instead",
            interview.interview_id,
            exc_info=True,
        )
    return _appended(persona, base, interview, employee)


def _appended(persona: Persona, base: str, interview: Interview, employee: Employee) -> str:
    when = (interview.confirmed_at or datetime.now(UTC)).date().isoformat()
    heading = f"## Interview with {employee.full_name}"
    if interview.role:
        heading += f", {interview.role}"
    parts = [f"{heading} ({when})"]
    for turn in interview.turns:
        parts += [f"### {' '.join(turn.question.split())}", turn.answer.strip()]
    section = "\n\n".join(parts)
    start = base.rstrip() if base.strip() else f"# {persona.name}"
    return f"{start}\n\n{section}\n"[:PROFILE_LIMIT]
