"""Admin portfolios become private personas; uploads join existing personal personas.

Employees remain the internal subject of documents and interviews. A portfolio import also
creates the library persona, its approved published profile, and explicit source links in
the upload's transaction. Re-uploading a portfolio reuses it and never overwrites a reviewed
profile.
"""

from datetime import UTC, datetime

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Document,
    Employee,
    Persona,
    PersonaContributor,
    PersonaKind,
    PersonaReviewStatus,
    PersonaRevision,
    PersonaSource,
    User,
)
from app.services.archive import Entry
from app.services.ingestion import register
from app.services.persona_access import later
from app.services.roles import is_admin


async def link_employee_documents(db: AsyncSession, persona_id: int, employee_id: int) -> bool:
    """Link the subject's uploaded documents, including files uploaded before their interview."""
    documents = select(Document.id).where(
        Document.employee_id == employee_id, Document.source_system == "upload"
    )
    ids = list(await db.scalars(documents))
    if not ids:
        return False
    added = await db.scalars(
        insert(PersonaSource)
        .values([{"persona_id": persona_id, "document_id": i} for i in ids])
        .on_conflict_do_nothing()
        .returning(PersonaSource.document_id)
    )
    return bool(list(added))


async def attach_uploads(
    db: AsyncSession, user: User, entries: list[Entry], employees: list[Employee], max_bytes: int
) -> list[int]:
    """Create personas for admin profiles and attach each subject's documents atomically."""
    profiles: dict[int, str] = {}
    for index in register.profile_entries(entries):
        if not is_admin(user):
            raise HTTPException(403, "Only admins can import persona portfolios")
        text = await run_in_threadpool(register.profile_text, entries[index], max_bytes)
        if text and register.from_profile(text).full_name:
            profiles[employees[index].id] = text.replace("\x00", "")[:50_000]

    changed = []
    for employee_id in sorted({e.id for e in employees}):
        employee = next(e for e in employees if e.id == employee_id)
        # Same lock as interview builds: a first upload and confirmation cannot create two.
        await db.execute(
            select(func.pg_advisory_xact_lock(func.hashtext(f"persona:individual:{employee_id}")))
        )
        contributor = exists().where(
            PersonaContributor.persona_id == Persona.id,
            PersonaContributor.employee_id == employee_id,
        )
        persona = await db.scalar(
            select(Persona)
            .where(Persona.kind == PersonaKind.INDIVIDUAL, contributor)
            .order_by(Persona.id)
            .limit(1)
            .with_for_update(key_share=True)
        )
        if persona is None and employee_id in profiles:
            persona = Persona(name=employee.full_name[:200], owner_id=user.user_id)
            db.add(persona)
            await db.flush()
            db.add(PersonaContributor(persona_id=persona.id, employee_id=employee_id))
            now = datetime.now(UTC)
            revision = PersonaRevision(
                persona_id=persona.id,
                number=1,
                profile=profiles[employee_id],
                created_by=user.user_id,
                status=PersonaReviewStatus.APPROVED,
                submitted_at=now,
                reviewed_by=user.user_id,
                reviewed_at=now,
                source_document_ids=list(
                    await db.scalars(
                        select(Document.id).where(
                            Document.employee_id == employee_id,
                            Document.filename.in_(
                                [
                                    entries[i].name
                                    for i in register.profile_entries(entries)
                                    if employees[i].id == employee_id
                                ]
                            ),
                        )
                    )
                ),
            )
            db.add(revision)
            await db.flush()
            persona.published_revision_id = revision.id
            persona.published_at = now
        if persona is not None and await link_employee_documents(db, persona.id, employee_id):
            persona.updated_at = later(persona.updated_at)
            changed.append(persona.id)
    return changed
