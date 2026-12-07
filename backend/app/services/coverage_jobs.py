"""Postgres-backed assessment scheduling, bounded retries and fenced job leases."""

import asyncio
import logging
import uuid
from datetime import UTC, datetime, timedelta
from time import monotonic

from fastapi import HTTPException
from sqlalchemy import case, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from app.models import Document, Employee, Interview, User
from app.models.models import ContributionCollection, CoverageJob, KnowledgeAssessment
from app.schemas.knowledge_assessment import AssessmentRequest
from app.services import coverage_analysis
from app.services import knowledge_assessment as coverage
from app.services.roles import is_admin

LOG = logging.getLogger(__name__)
MAX_ATTEMPTS = 1
JOB_SECONDS = coverage_analysis.AI_SECONDS + 20


def now():
    return datetime.now(UTC)


async def ensure(db, user, request, settings, *, retry=False, viewing=False):
    """Schedule stale inputs once. Repeated status reads never reset failed jobs."""
    snap = await coverage.snapshot(db, user, request, settings)
    if snap.collection_id:
        request = request.model_copy(update={"collection_id": snap.collection_id})
    dependency = None
    if request.combined and snap.collection_id:
        base = await ensure(db, user, AssessmentRequest(
            contribution=True, collection_id=snap.collection_id
        ), settings, retry=retry, viewing=viewing)
        if base.state == "failed":
            base.message = "The supporting document assessment failed. Retry to continue."
            return base
        if base.state in {"queued", "running"}:
            base.message = ("Your document assessment is in progress. "
                            "The combined review follows automatically.")
            dependency = base
    state = await coverage.current(db, user, snap)
    if not (state.eligible or state.pending or snap.context.get("answers")):
        return state
    identity = (user.user_id, snap.scope_key, snap.focus_key)
    job = await db.get(CoverageJob, identity, populate_existing=True)
    if (state.state == "current" and job is not None
            and job.fingerprint == snap.fingerprint and job.status in {"complete", "failed"}):
        return state
    if retry and job and job.status == "failed":
        await db.execute(update(CoverageJob).where(
            CoverageJob.user_id == user.user_id, CoverageJob.scope_key == snap.scope_key,
            CoverageJob.focus_key == snap.focus_key, CoverageJob.status == "failed",
        ).values(status="queued", attempts=0, available_at=now(), updated_at=now()))
    if job is None or job.fingerprint != snap.fingerprint or job.status == "complete":
        values = dict(user_id=user.user_id, scope_key=snap.scope_key, focus_key=snap.focus_key,
                      fingerprint=snap.fingerprint, request=request.model_dump(mode="json"),
                      available_at=now() + timedelta(seconds=2),
                      updated_at=now(), requested_at=now())
        statement = insert(CoverageJob).values(**values)
        await db.execute(statement.on_conflict_do_update(
            index_elements=["user_id", "scope_key", "focus_key"],
            set_={
                **{k: values[k] for k in (
                    "request", "fingerprint", "available_at", "updated_at", "requested_at",
                )},
                "generation": CoverageJob.generation + 1, "attempts": 0, "analyzed": 0,
                # Let an old in-flight call finish; it cannot publish its superseded result.
                "status": case((CoverageJob.status == "running", "running"), else_="queued"),
            },
            where=or_(CoverageJob.fingerprint != snap.fingerprint,
                      CoverageJob.status == "complete"),
        ))
        job = await db.get(CoverageJob, identity, populate_existing=True)
    if viewing and job.status in {"queued", "running"}:
        # Only a visible client's status poll renews permission to start an AI call.
        await db.execute(update(CoverageJob).where(
            CoverageJob.user_id == user.user_id, CoverageJob.scope_key == snap.scope_key,
            CoverageJob.focus_key == snap.focus_key,
        ).values(active_until=now() + timedelta(seconds=8)))
    state.state = job.status if job.status in {"queued", "running", "failed"} else "queued"
    state.analyzed = min(job.analyzed, state.eligible)
    if state.state == "failed":
        state.message = "The assessment could not finish. Your documents are saved."
    elif (state.state == "queued" and not state.pending
          and now() - job.requested_at > timedelta(minutes=2)):
        state.message = "The assessment is still queued. You can continue and check back here."
    return dependency or state


async def schedule_employee(db, employee_id, settings, *, document_id):
    """Schedule the automatic focus in the caller's assessment transaction."""
    employee = await db.get(Employee, employee_id)
    if employee is None:
        return
    affected = or_(ContributionCollection.document_ids.contains([document_id]),
                   Interview.document_id == document_id)
    collections = await db.execute(select(ContributionCollection, Interview.status)
        .outerjoin(Interview, Interview.interview_id == ContributionCollection.interview_id)
        .where(affected))
    captures = collections.all()
    for collection, status in captures:
        owner = await db.get(User, collection.user_id)
        combined = status == "completed"
        await ensure(db, owner, AssessmentRequest(
            contribution=True, collection_id=collection.id,
            interview_id=collection.interview_id if combined else None, combined=combined,
        ), settings)
    # The original employee-level endpoint still serves standalone document uploads.
    if captures:
        return
    ids = {employee.user_id} if employee.user_id else set()
    # Admin uploads for an employee without a login still get their own private result.
    ids.update(await db.scalars(select(Document.uploaded_by).where(
        Document.employee_id == employee_id, Document.uploaded_by.is_not(None),
    )))
    for user_id in ids:
        user = await db.get(User, user_id)
        if user and (is_admin(user) or user.user_id == employee.user_id):
            await ensure(db, user, AssessmentRequest(employee_id=employee_id), settings)


async def claim(sessions, settings):
    async with sessions.begin() as db:
        # Count interrupted attempts too; a permanently broken provider cannot loop forever.
        await db.execute(update(CoverageJob).where(
            CoverageJob.status == "running", CoverageJob.lease_until < now(),
            CoverageJob.attempts >= MAX_ATTEMPTS,
        ).values(status="failed", updated_at=now()))
        job = await db.scalar(select(CoverageJob).where(
            CoverageJob.active_until > now(),
            or_(
                (CoverageJob.status == "queued") & (CoverageJob.available_at <= now()),
                (CoverageJob.status == "running") & (CoverageJob.lease_until < now()),
            ),
        ).order_by(CoverageJob.available_at).with_for_update(skip_locked=True).limit(1))
        if job is None:
            return None
        job.status, job.lease_token = "running", uuid.uuid4()
        job.lease_until = now() + timedelta(seconds=JOB_SECONDS + 15)
        job.updated_at = now()
        job.attempts += 1
        return {key: getattr(job, key) for key in (
            "user_id", "scope_key", "focus_key", "generation", "lease_token",
            "request", "fingerprint", "attempts", "requested_at",
        )}


def owned(job):
    return (
        CoverageJob.status == "running", CoverageJob.lease_until > now(),
        CoverageJob.user_id == job["user_id"], CoverageJob.scope_key == job["scope_key"],
        CoverageJob.focus_key == job["focus_key"], CoverageJob.lease_token == job["lease_token"],
    )


async def finish(sessions, job, *, retry=False, failed=False, waiting=False):
    async with sessions.begin() as db:
        row = await db.scalar(select(CoverageJob).where(*owned(job)).with_for_update())
        if row is None:
            return
        superseded = row.generation != job["generation"]
        row.status = (
            "queued" if superseded or retry or waiting else "failed" if failed else "complete"
        )
        delay = 3 if waiting or superseded else 5 * row.attempts
        row.available_at = now() + timedelta(seconds=delay)
        row.lease_token = row.lease_until = None
        if waiting or superseded:
            row.attempts = 0
        # Preserve the age while waiting for stuck ingestion, so the UI can fail open.
        if not waiting:
            row.updated_at = now()


async def perform(sessions, settings, job):
    started = monotonic()
    try:
        async with asyncio.timeout(JOB_SECONDS):
            request = AssessmentRequest.model_validate(job["request"])
            async with sessions() as db:
                generation = await db.scalar(select(CoverageJob.generation).where(*owned(job)))
                if generation is None:
                    return
                user = await db.get(User, job["user_id"])
                if user is None:
                    return
                snap = await coverage.snapshot(db, user, request, settings)
            if snap.fingerprint != job["fingerprint"]:
                async with sessions.begin() as db:
                    user = await db.get(User, job["user_id"])
                    if user:
                        await ensure(db, user, request, settings)
                await finish(sessions, job, waiting=bool(
                    snap.state.pending or snap.document_ids or snap.context.get("answers")
                ))
                return
            if snap.state.pending:
                await finish(sessions, job, waiting=True)
                return
            if not snap.document_ids and not snap.context.get("answers"):
                await finish(sessions, job)
                return
            async with sessions.begin() as db:
                if request.combined:
                    excerpts = []
                    if snap.document_ids:
                        base = await ensure(db, user, AssessmentRequest(
                            contribution=True, collection_id=snap.collection_id
                        ), settings)
                        if base.state == "failed":
                            raise ValueError("Supporting document assessment failed")
                        if not base.result:
                            await finish(sessions, job, waiting=True)
                            return
                        excerpts.append({"document_assessment": base.result.model_dump(
                            mode="json", include={"signals", "readiness_reason", "suggestions"}
                        )})
                else:
                    excerpts = await coverage_analysis.material(db, snap)
                await db.execute(update(CoverageJob).where(
                    *owned(job), CoverageJob.generation == job["generation"],
                ).values(analyzed=len(snap.document_ids)))
            async with sessions.begin() as db:
                if await db.scalar(select(CoverageJob.generation).where(*owned(job))) is None:
                    return
                user = await db.get(User, job["user_id"])
                if user is None:
                    return
                latest = await coverage.snapshot(db, user, request, settings)
                if latest.fingerprint != snap.fingerprint:
                    await ensure(db, user, request, settings)
            if latest.fingerprint != snap.fingerprint:
                await finish(sessions, job, waiting=True)
                return
            async with sessions() as db:
                active = await db.scalar(select(CoverageJob.active_until).where(
                    *owned(job), CoverageJob.generation == job["generation"],
                ))
            if active is None or active <= now():
                await finish(sessions, job, waiting=True)
                return
            result = await coverage_analysis.enhance(settings, snap, excerpts)
            async with sessions.begin() as db:
                row = await db.scalar(select(CoverageJob).where(*owned(job)).with_for_update())
                if row is None:
                    return
                user = await db.get(User, job["user_id"])
                if user is None:
                    return
                latest = await coverage.snapshot(db, user, request, settings)
                if row.generation != job["generation"] or latest.fingerprint != snap.fingerprint:
                    row.status = "queued"
                    row.lease_token = row.lease_until = None
                    row.available_at = now() + timedelta(seconds=2)
                    return
                await save_result(db, user.user_id, snap, result)
                row.status = "complete"
                row.lease_token = row.lease_until = None
                row.analyzed = len(snap.document_ids)
                row.updated_at = now()
            LOG.info("coverage_complete seconds=%.2f mode=%s",
                     monotonic() - started, result.mode)
    except Exception as error:
        LOG.warning("coverage_failed type=%s seconds=%.2f",
                    type(error).__name__, monotonic() - started)
        permanent = isinstance(error, HTTPException) and error.status_code in {401, 403, 404}
        retry = not permanent and job["attempts"] < MAX_ATTEMPTS
        await finish(sessions, job, retry=retry, failed=not retry)


async def save_result(db, user_id, snap, result):
    await db.execute(insert(KnowledgeAssessment).values(
        user_id=user_id, scope_key=snap.scope_key, focus_key=snap.focus_key,
        fingerprint=snap.fingerprint, result=result.model_dump(mode="json"),
    ).on_conflict_do_update(
        index_elements=["user_id", "scope_key", "focus_key"],
        set_={"fingerprint": snap.fingerprint, "result": result.model_dump(mode="json")},
    ))
