"""Process one uploaded document into searchable sections and chunks.

load -> split -> embed -> save, recorded as one row in ingestion_jobs. The new sections and
chunks replace the old ones in a single transaction, so a retry or reprocess never leaves stale
or duplicate chunks, and search keeps using the old ones until the new ones are saved.
A persona profile also fills its employee's name, title, office and discipline in that
transaction (employee.py, EmployeeExtraction.md).

Reading files and calling the embedding api block, so those steps run in a thread
(asyncio.to_thread) and the server keeps answering other requests meanwhile.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from langchain_core.documents import Document as LCDocument
from langchain_core.embeddings import Embeddings
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.models import Chunk, Document, Employee, IngestionFailure, IngestionJob, Section
from app.services import storage
from app.services.ingestion.embedder import EmbeddingError, azure_embeddings, embed_texts
from app.services.ingestion.employee import EmployeeInfo, profile_info, update_employee
from app.services.ingestion.loader import LoadError, MarkdownLoader
from app.services.ingestion.splitter import SectionSplitter

LOG = logging.getLogger(__name__)

STEP = "ingest"  # ingestion_jobs.step: one job covers the whole run
# change when loading, splitting or embedding changes, so old documents can be found and redone
PIPELINE_VERSION = "3"
ACTIVE = ("queued", "running")
STALE_AFTER = timedelta(minutes=30)  # a job still running after this was interrupted

Result = Literal["indexed", "failed", "running", "missing"]


@dataclass(frozen=True)
class Job:
    """What the run needs, read when the job starts."""

    id: int
    raw_path: str
    filename: str
    employee_id: int
    persona: str


async def start_job(db: AsyncSession, document_id: int, settings: Settings) -> Job | Result:
    """Record a new running job for the document.

    Returns:
        The job, "missing" if the document doesn't exist, or "running" if another run of it
        is still going.
    """
    # locking the row makes a second run wait here, then see the first one's job
    doc = await db.get(Document, document_id, with_for_update=True)
    if doc is None:
        return "missing"
    now = datetime.now(UTC)
    # a job that never finished (e.g. the server restarted mid-run) would block every retry
    stale = await db.scalars(
        select(IngestionJob).where(
            IngestionJob.document_id == document_id,
            IngestionJob.step == STEP,
            IngestionJob.status.in_(ACTIVE),
            func.coalesce(IngestionJob.started_at, IngestionJob.created_at) < now - STALE_AFTER,
        )
    )
    for old in stale.all():
        old.status, old.finished_at = "failed", now
        db.add(
            IngestionFailure(job_id=old.id, document_id=document_id, step=STEP, error="Interrupted")
        )
    await db.flush()  # so the check below no longer counts them
    active = await db.scalar(
        select(IngestionJob.id).where(
            IngestionJob.document_id == document_id,
            IngestionJob.step == STEP,
            IngestionJob.status.in_(ACTIVE),
        )
    )
    if active is not None:
        return "running"

    last = await db.scalar(
        select(func.max(IngestionJob.attempt)).where(
            IngestionJob.document_id == document_id, IngestionJob.step == STEP
        )
    )
    job = IngestionJob(
        document_id=document_id,
        step=STEP,
        status="running",
        attempt=(last or 0) + 1,
        pipeline_version=PIPELINE_VERSION,
        embedding_model=settings.embed_model,
        started_at=now,
    )
    db.add(job)
    # a reprocess stays "indexed", so chat keeps the old chunks until the new ones are in
    if doc.status != "indexed":
        doc.status, doc.error = "processing", None
    doc.updated_at = now
    await db.flush()
    # read here, not through doc.employee: async sessions can't load relationships lazily
    persona = await db.scalar(select(Employee.full_name).where(Employee.id == doc.employee_id))
    return Job(job.id, doc.raw_path, doc.filename, doc.employee_id, persona)


async def save(
    db: AsyncSession,
    document_id: int,
    job_id: int,
    chunks: list[LCDocument],
    vectors: list[list[float]],
    model: str,
    employee: EmployeeInfo | None = None,
) -> bool:
    """Replace the document's sections and chunks and mark it indexed.

    Args:
        employee: What a persona profile says about its employee, written onto the
            document's own employee row. None for every other document.

    Returns:
        False if the document was deleted, or the job was given up on, while it ran.
    """
    doc = await db.get(Document, document_id, with_for_update=True)
    job = await db.get(IngestionJob, job_id)
    if doc is None or job is None or job.status != "running":
        return False
    # the database cascade removes the old chunks with their sections
    await db.execute(delete(Section).where(Section.document_id == document_id))
    sections: dict[int, Section] = {}
    for chunk, vector in zip(chunks, vectors, strict=True):
        meta = chunk.metadata
        page = meta.get("page")  # PDFs only; a section never spans two pages
        section = sections.get(meta["section_index"])
        if section is None:
            section = Section(
                document_id=document_id,
                ordinal=meta["section_index"],
                heading=meta["section"],
                page_start=page,
                page_end=page,
                content=meta["section_text"],
                chunks=[],
            )
            sections[meta["section_index"]] = section
            db.add(section)
        section.chunks.append(
            Chunk(
                ordinal=meta["chunk_index"],
                page_start=page,
                page_end=page,
                context_header=meta["context_header"],
                content=chunk.page_content,
                embedding=vector,
            )
        )
    if employee is not None:
        # a doc_type set at upload (an interview) wins over the file name
        doc.doc_type = doc.doc_type or "profile"
        other = await update_employee(db, doc.employee_id, employee)
        if other:
            # ids only: the name is personal data and stays on the document
            LOG.warning(
                "document %s profiles someone other than employee %s", document_id, doc.employee_id
            )
            doc.fields = {**doc.fields, "employee_name": other}
    now = datetime.now(UTC)
    doc.status, doc.error, doc.indexed_at, doc.updated_at = "indexed", None, now, now
    doc.embedding_model, doc.pipeline_version = model, PIPELINE_VERSION
    job.status, job.finished_at = "succeeded", now
    return True


async def record_failure(
    db: AsyncSession, document_id: int, job_id: int, step: str, error: Exception,
) -> None:
    """Close the job as failed and keep the error, without touching the saved chunks."""
    doc = await db.get(Document, document_id, with_for_update=True)
    job = await db.get(IngestionJob, job_id)
    if doc is None or job is None:
        return  # the document was deleted while it ran
    # loader and embedder messages are written for users; anything else could hold file text
    known = isinstance(error, LoadError | EmbeddingError)
    message = str(error) if known else f"Processing failed at the {step} step"
    now = datetime.now(UTC)
    job.status, job.finished_at = "failed", now
    db.add(
        IngestionFailure(
            job_id=job_id,
            document_id=document_id,
            step=step,
            error=message,
            # for debugging; types only, a message could contain document text
            details={
                "type": type(error).__name__,
                "cause": type(error.__cause__).__name__ if error.__cause__ else None,
            },
        )
    )
    # an indexed document keeps its old chunks and stays searchable, with the error shown
    if doc.status != "indexed":
        doc.status = "failed"
    doc.error, doc.updated_at = message, now


async def ingest_document(
    document_id: int,
    *,
    settings: Settings | None = None,
    sessions: async_sessionmaker[AsyncSession] | None = None,
    embeddings: Embeddings | None = None,
) -> Result:
    """Load, split, embed and save one document. Safe to call again to retry or reprocess.

    Args:
        document_id: The documents row to process.
        settings: Defaults to the app settings.
        sessions: Defaults to the app database; tests pass the test database.
        embeddings: Defaults to Azure OpenAI; tests pass a fake model.

    Returns:
        "indexed", "failed" (the reason is on the document and in ingestion_failures),
        "running" if another run of this document hasn't finished, or "missing".
    """
    settings = settings or get_settings()
    sessions = sessions or get_sessionmaker()
    async with sessions.begin() as db:
        job = await start_job(db, document_id, settings)
    if isinstance(job, str):
        return job

    step = "load"
    try:
        path = storage.locate(job.raw_path, settings.storage_path)
        # stored files have random names, so the source is the name it was uploaded with
        metadata = {
            "source": job.filename,
            "document_id": document_id,
            "employee_id": job.employee_id,
            "persona": job.persona,
        }
        pages = await asyncio.to_thread(MarkdownLoader(path, metadata, settings=settings).load)
        employee = profile_info(job.filename, pages)
        step = "split"
        chunks = await asyncio.to_thread(SectionSplitter().split_documents, pages)
        if not chunks:
            raise LoadError(f"{job.filename}: no text found")
        step = "embed"
        model = embeddings or azure_embeddings(settings)
        texts = [f"{c.metadata['context_header']}\n{c.page_content}" for c in chunks]
        vectors = await asyncio.to_thread(embed_texts, model, texts)
        step = "save"
        async with sessions.begin() as db:
            saved = await save(
                db, document_id, job.id, chunks, vectors, settings.embed_model, employee
            )
        result = "indexed" if saved else "failed"
    except Exception as error:
        # only the type is logged: the message could contain document text
        LOG.warning(
            "ingesting document %s failed at %s: %s", document_id, step, type(error).__name__
        )
        async with sessions.begin() as db:
            await record_failure(db, document_id, job.id, step, error)
        result = "failed"

    # Ingestion is committed before advisory scheduling. Reconciliation recovers missed work.
    try:
        from app.services.coverage_jobs import schedule_employee

        async with sessions.begin() as db:
            await schedule_employee(db, job.employee_id, settings, document_id=document_id)
    except Exception as error:
        LOG.warning("coverage_schedule_failed type=%s", type(error).__name__)
    return result
