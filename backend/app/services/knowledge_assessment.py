"""Access-scoped collection snapshots and completed assessment reads."""

import hashlib
import json
from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.models import Chunk, Document, Employee, Interview, Section, User
from app.models.models import ContributionCollection, KnowledgeAssessment
from app.schemas.knowledge_assessment import AssessmentRequest, AssessmentResult, AssessmentState
from app.services.contribution_sources import collection_for
from app.services.document_access import visible_to
from app.services.persona_access import readable_sources, visible_persona
from app.services.retrieval import searchable_document
from app.services.roles import is_admin

RUBRIC_VERSION = "9-complete-summary"
DIMENSIONS = ["knowledge", "example", "reasoning", "outcome"]
GENERAL_TOPICS = ["Working methods", "Project decisions", "Lessons and practical advice"]


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def normalized(text: str) -> str:
    return " ".join(text.split()).casefold()


@dataclass
class Snapshot:
    scope_key: str
    focus_key: str
    fingerprint: str
    state: AssessmentState
    document_ids: list[int]
    context: dict
    collection_id: UUID | None = None


async def snapshot(
    db: AsyncSession, user: User, request: AssessmentRequest, settings: Settings
) -> Snapshot:
    focus = request.model_dump(include={"role", "topics", "focus"})
    context = dict(focus)
    collection = None
    if request.contribution:
        if request.collection_id:
            collection = await db.get(ContributionCollection, request.collection_id)
            if (
                collection is None or collection.user_id != user.user_id
                or (request.interview_id and collection.interview_id != request.interview_id)
            ):
                raise HTTPException(404, "Collection not found")
        else:
            collection = await collection_for(db, user, request.interview_id)
        scope_key = f"collection:{collection.id}" if collection else "draft"
        scope = Document.id.in_(collection.document_ids if collection else [])
        label = "Supporting documents"
        if request.combined:
            interview = await db.scalar(select(Interview).where(
                Interview.interview_id == request.interview_id, Interview.user_id == user.user_id
            ).options(selectinload(Interview.turns)).execution_options(populate_existing=True))
            if not interview or interview.status != "completed":
                raise HTTPException(409, "Complete the interview before reviewing coverage")
            scope_key = f"review:{interview.interview_id}"
            context.update(role=interview.role, topics=interview.topics,
                           answers=[(t.question, t.answer) for t in interview.turns])
    elif request.persona_id is not None:
        persona = await visible_persona(db, user, request.persona_id)
        scope_key = f"persona:{persona.id}"
        scope = Document.id.in_(readable_sources(user, persona.id))
        label = f"Accessible sources for {persona.name}"
        context["persona_description"] = persona.description
    else:
        query = select(Employee)
        if request.employee_id is None:
            query = query.where(Employee.user_id == user.user_id)
            scope_key = "own"
        else:
            query = query.where(Employee.id == request.employee_id)
            if not is_admin(user):
                query = query.where(Employee.user_id == user.user_id)
            scope_key = f"employee:{request.employee_id}"
        employee = await db.scalar(query)
        if employee is None and request.employee_id is not None:
            raise HTTPException(404, "Employee not found")
        scope = Document.employee_id == (employee.id if employee else -1)
        if employee:
            scope_key = f"employee:{employee.id}"
            if not (request.role or request.topics or request.focus):
                interview = await db.scalar(select(Interview).where(
                    Interview.employee_id == employee.id, Interview.user_id == user.user_id
                ).order_by(Interview.created_at.desc()).limit(1))
                if interview:
                    context.update(role=interview.role or "", topics=interview.topics or [])
        label = f"Documents for {employee.full_name}" if employee else "Your employee profile"

    has_chunks = exists(
        select(Chunk.id).join(Section, Section.id == Chunk.section_id).where(
            Section.document_id == Document.id, Chunk.embedding.is_not(None)
        )
    )
    rows = (await db.execute(
        select(
            Document.id, Document.filename, Document.status, Document.sha256,
            Document.indexed_at, Document.updated_at, Document.embedding_model,
            Document.pipeline_version, Document.source_system, Document.employee_id,
            (searchable_document(settings.embed_model) & has_chunks).label("eligible"),
        ).where(scope, visible_to(user)).order_by(Document.id)
    )).mappings().all()
    if request.contribution and len({r["employee_id"] for r in rows}) == 1:
        person = await db.get(Employee, rows[0]["employee_id"])
        if person:
            label = person.full_name
    eligible = [r["id"] for r in rows if r["eligible"]]
    pending_states = {"uploaded", "registered", "processing", "cleaned", "enriched"}
    if not request.contribution:
        pending_states.add("on_hold")
    pending = sum(r["status"] in pending_states for r in rows)
    failed = sum(r["status"] in {"failed", "excluded"} for r in rows)
    focus_key = digest(focus)
    fingerprint = digest({
        "sources": [{k: v for k, v in row.items() if k != "employee_id"} for row in rows],
        "context": context,
        "rubric": RUBRIC_VERSION, "model": settings.assessment_model or settings.chat_model,
        "embedding_model": settings.embed_model,
    })
    return Snapshot(scope_key, focus_key, fingerprint, AssessmentState(
        state="not_checked", scope_label=label, eligible=len(eligible), pending=pending,
        failed=failed, unavailable=len(rows) - len(eligible) - pending - failed,
    ), eligible, context, collection.id if collection else None)


async def current(db: AsyncSession, user: User, snap: Snapshot) -> AssessmentState:
    saved = await db.get(
        KnowledgeAssessment, (user.user_id, snap.scope_key, snap.focus_key),
        populate_existing=True,
    )
    if saved is not None and saved.fingerprint == snap.fingerprint:
        snap.state.state = "current"
        snap.state.result = AssessmentResult.model_validate(saved.result)
        snap.state.analyzed = snap.state.eligible
    return snap.state
