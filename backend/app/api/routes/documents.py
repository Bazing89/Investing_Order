import logging
import uuid
import zipfile
import zlib
from contextlib import suppress
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from langchain_core.embeddings import Embeddings
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import joinedload

from app.api.deps import CurrentUser, DbSession, RebuildTrees, get_embeddings
from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.models import Document, Employee, Interview, PersonaSource, PersonaSummary, User
from app.models.models import ContributionCollection
from app.schemas import DocumentRead
from app.schemas.admin import DocumentUpdate
from app.services import access_log, archive, persona_import, raptor, storage
from app.services.access_changes import recheck
from app.services.contribution_sources import collection_for
from app.services.document_access import visible_to
from app.services.ingestion import register
from app.services.ingestion.pipeline import ingest_document
from app.services.roles import can_set_privacy, is_admin

router = APIRouter(prefix="/documents", tags=["documents"])

LOG = logging.getLogger(__name__)


# runs the ingestion pipeline for one uploaded document, after the upload response is sent,
# then rebuilds the RAPTOR trees of the personas built from it (raptor.py). the pipeline
# records its own failures on the document (status "failed" + error), this only catches what
# it can't record, like the database being down, since there's no request left to report to
async def _ingest_in_background(
    document_id: int,
    settings: Settings,
    sessions: async_sessionmaker[AsyncSession],
    embeddings: Embeddings | None,
    rebuild: bool = True,
) -> None:
    try:
        result = await ingest_document(
            document_id, settings=settings, sessions=sessions, embeddings=embeddings
        )
        if result == "indexed" and rebuild:
            await raptor.rebuild_for_document(document_id, settings, sessions, embeddings)
    except Exception:
        LOG.exception("Could not run ingestion for document %s", document_id)


# picks the employee profile the upload belongs to
# no employee_id: your own profile, made on your first upload
# (prd 6.1: files go on the person's profile)
# employee_id: admins can upload for anyone, everyone else for their own profile.
async def _target_employee(db: DbSession, user: User, employee_id: int | None) -> Employee:
    if employee_id is not None:
        employee = await db.get(Employee, employee_id)
        # 404 instead of 403 so people can't check which employee ids exist
        if employee is None or not await _can_upload_to(db, user, employee):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
        return employee

    employee = await db.scalar(select(Employee).where(Employee.user_id == user.user_id))
    if employee is not None:
        return employee

    # strip first, a name of only spaces would break the db's non-blank full_name check
    full_name = (user.name or "").strip() or user.email
    employee = Employee(full_name=full_name, user_id=user.user_id)
    try:
        # savepoint, so a failed insert only undoes itself. a full rollback would expire
        # `user`, and reading user.user_id after that breaks under async
        async with db.begin_nested():
            db.add(employee)
    except IntegrityError:
        # two first uploads at the same time, the other request made the profile already
        employee = await db.scalar(select(Employee).where(Employee.user_id == user.user_id))
        if employee is None:
            raise  # not a race after all, show the real db error instead of a confusing one
    return employee


# what a damaged, encrypted or oddly compressed zip member raises when it's read
_BROKEN_MEMBER = (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, EOFError)


# drops a zip member that was stored before it turned out to be skipped
async def _discard(saved_paths: list[Path]) -> None:
    path = saved_paths.pop()
    with suppress(OSError):
        await run_in_threadpool(storage.delete, path)


# opens the entry and streams it to disk, closing a zip member's stream after
def _store(entry: archive.Entry, folder: Path, suffix: str, max_bytes: int) -> storage.StoredFile:
    source = entry.open()
    try:
        return storage.save(source, folder, suffix, max_bytes)
    finally:
        if entry.from_zip:
            source.close()  # a plain upload's file is closed by fastapi


async def _can_upload_to(db: DbSession, user: User, employee: Employee) -> bool:
    return is_admin(user) or employee.user_id == user.user_id


# the employee each entry goes on. with employee_id, all of them go there. otherwise a
# group holding a persona profile goes on that persona (EmployeeExtraction.md
# "Registration"), and the rest go on the upload's only persona, or on your own profile
async def _assign_employees(
    db: DbSession,
    user: User,
    entries: list[archive.Entry],
    employee_id: int | None,
    max_bytes: int,
    import_personas: bool = False,
) -> list[Employee]:
    # Check before employee_id, so an explicit target cannot bypass portfolio permissions.
    if (import_personas or register.profile_entries(entries)) and not is_admin(user):
        raise HTTPException(403, "Only admins can import persona portfolios")
    if import_personas and employee_id is not None:
        raise HTTPException(422, "Persona imports use the person named in each portfolio profile")
    if employee_id is not None:
        return [await _target_employee(db, user, employee_id)] * len(entries)
    names: dict[int, str | None] = {}
    for index in register.profile_entries(entries):
        try:
            names[index] = await run_in_threadpool(register.profile_name, entries[index], max_bytes)
        except _BROKEN_MEMBER:
            names[index] = None  # storing it fails with a clear 422 below
    try:
        personas = register.profile_names(entries, names)
    except register.RegistrationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)
        ) from None
    if import_personas and (not entries or any(e.group not in personas for e in entries)):
        raise HTTPException(
            422, "Each imported portfolio needs a persona profile with a labelled name"
        )
    by_group = {
        group: await register.persona_employee(db, user, name) for group, name in personas.items()
    }
    only = {employee.id: employee for employee in by_group.values()}
    fallback = next(iter(only.values())) if len(only) == 1 else None
    if fallback is None and any(entry.group not in by_group for entry in entries):
        fallback = await _target_employee(db, user, None)
    return [by_group.get(entry.group, fallback) for entry in entries]


# lists the documents the user is allowed to see, newest first
# employee_id and project_no only narrow the list, they never grant access
@router.get("", response_model=list[DocumentRead])
async def list_documents(
    current_user: CurrentUser,
    db: DbSession,
    employee_id: int | None = None,
    project_no: str | None = None,
    uploaded_by: str | None = None,
    contribution: str | None = None,
) -> list[Document]:
    query = (
        select(Document)
        .options(joinedload(Document.employee))
        .where(visible_to(current_user))
        .order_by(Document.uploaded_at.desc(), Document.id.desc())
    )
    if contribution:
        try:
            capture_id = None if contribution == "draft" else uuid.UUID(contribution)
        except ValueError:
            raise HTTPException(422, "Invalid interview identifier") from None
        collection = await collection_for(db, current_user, capture_id)
        source_ids = list(collection.document_ids) if collection else []
        if capture_id:
            transcript_id = await db.scalar(select(Interview.document_id).where(
                Interview.interview_id == capture_id, Interview.user_id == current_user.user_id
            ))
            if transcript_id:
                source_ids.append(transcript_id)
        query = query.where(Document.id.in_(source_ids))
    if uploaded_by is not None:
        if uploaded_by != "me":
            raise HTTPException(status_code=422, detail="uploaded_by must be me")
        query = query.where(Document.uploaded_by == current_user.user_id)
    if employee_id is not None:
        query = query.where(Document.employee_id == employee_id)
    if project_no is not None:
        query = query.where(Document.project_no == project_no)

    return list(await db.scalars(query))


# uploads one or more files (multipart form, field name "files")
# all or nothing: if one file is bad, none of them are saved
# a .zip becomes one document per supported file inside it (archive.members). junk, eval
# files and unsupported types in it are skipped
# a persona profile in the upload decides whose employee row its portfolio goes on, see
# _assign_employees. with no profile and no employee_id, files go on your own profile
# Only admins import portfolios; they also create private personas and link their sources.
# a file already on the profile (from before or earlier in this upload) is skipped, not an
# error, so the same files or portfolio can be sent again after adding to them. the response
# lists only the new documents, and is empty if nothing was new
# once they're saved, each file is processed into the knowledge base (load, split, embed,
# save chunks) in the background, after the response is sent. so the response says
# "uploaded", and the status moves on to "processing" and then "ready" or "failed"
# note: max_upload_mb is only checked after Starlette has already received the whole body,
# so a huge upload still fills the server's temp disk first. the real limit belongs in front
# of the server (e.g. nginx client_max_body_size) once we're in docker
@router.post("", response_model=list[DocumentRead], status_code=status.HTTP_201_CREATED)
async def upload_documents(
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    sessions: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
    embeddings: Annotated[Embeddings | None, Depends(get_embeddings)],
    background_tasks: BackgroundTasks,
    rebuild_trees: RebuildTrees,
    files: Annotated[list[UploadFile], File()],
    employee_id: Annotated[int | None, Form()] = None,
    import_personas: Annotated[bool, Form()] = False,
    contribution: Annotated[bool, Form()] = False,
    interview_id: Annotated[uuid.UUID | None, Form()] = None,
) -> list[Document]:
    if len(files) > settings.max_upload_files:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"At most {settings.max_upload_files} files per upload",
        )

    # check every name and type, and open every zip, before anything touches the disk
    max_zip_bytes = settings.max_zip_mb * 1024 * 1024
    entries: list[archive.Entry] = []
    for file in files:
        try:
            name = archive.check_name(file.filename or "")
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)
            ) from None
        suffix = Path(name).suffix.lower()
        if suffix == archive.ZIP_SUFFIX:
            if (file.size or 0) > max_zip_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail=f"{name}: larger than {settings.max_zip_mb} MB",
                )
            try:
                entries += await run_in_threadpool(
                    archive.members, file.file, name, settings.max_zip_files, max_zip_bytes
                )
            except archive.ArchiveError as error:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)
                ) from None
            continue
        if suffix not in storage.ALLOWED_SUFFIXES:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"{name}: file type not supported",
            )
        entries.append(archive.Entry(name, lambda file=file: archive.rewound(file.file)))

    max_bytes = settings.max_upload_mb * 1024 * 1024
    employees = await _assign_employees(
        db, current_user, entries, employee_id, max_bytes, import_personas
    )

    collection = None
    if contribution or interview_id:
        collection = await collection_for(db, current_user, interview_id, create=True, resume=True)
    duplicate_ids: set[int] = set()
    saved_paths: list[Path] = []
    docs: list[Document] = []
    seen_hashes: set[tuple[int, str]] = set()
    unzipped = 0
    try:
        for entry, employee in zip(entries, employees, strict=True):
            name = entry.name
            folder = settings.storage_path / "uploads" / str(employee.id)
            try:
                stored = await run_in_threadpool(
                    _store, entry, folder, Path(name).suffix.lower(), max_bytes
                )
            except storage.FileTooLarge:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail=f"{name}: larger than {settings.max_upload_mb} MB",
                ) from None
            except _BROKEN_MEMBER:
                if not entry.from_zip:
                    raise
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"{entry.source_path}: could not be unzipped",
                ) from None
            saved_paths.append(stored.path)
            if entry.from_zip:
                # a zip's declared sizes can lie, so the real bytes are counted too
                unzipped += stored.size
                if unzipped > max_zip_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=f"Zip contents larger than {settings.max_zip_mb} MB",
                    )

            if stored.size == 0:
                if entry.from_zip:
                    # an empty placeholder in a portfolio isn't worth failing it
                    await _discard(saved_paths)
                    continue
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"{name}: file is empty",
                )
            # same file twice on one profile (in this batch or from before)
            already_there = await db.scalar(
                select(Document.id).where(
                    Document.employee_id == employee.id, Document.sha256 == stored.sha256
                )
            )
            if already_there is not None or (employee.id, stored.sha256) in seen_hashes:
                if already_there is not None:
                    duplicate_ids.add(already_there)
                await _discard(saved_paths)
                continue
            seen_hashes.add((employee.id, stored.sha256))

            doc = Document(
                employee=employee,
                uploaded_by=current_user.user_id,
                filename=name,
                title=Path(name).stem or name,
                sha256=stored.sha256,
                # saved relative to storage_path, so the same row works in docker (/data)
                # and when the backend runs locally (backend/data)
                raw_path=stored.path.relative_to(settings.storage_path).as_posix(),
                source_path=entry.source_path,
                source_system="upload",
            )
            db.add(doc)
            docs.append(doc)

        try:
            await db.flush()
            if collection is not None:
                collection.document_ids = sorted({
                    *collection.document_ids, *duplicate_ids, *(doc.id for doc in docs)
                })
            personas = await persona_import.attach_uploads(
                db, current_user, entries, employees, max_bytes
            )
            await db.commit()
        except IntegrityError:
            # same file uploaded by another request at the same moment (unique employee + sha256)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="A file was already uploaded"
            ) from None
    except BaseException:
        await db.rollback()
        for path in saved_paths:
            # one stuck file shouldn't stop the rest, or hide the real error (413, 409...)
            with suppress(OSError):
                await run_in_threadpool(storage.delete, path)
        raise

    # only after the commit, so the pipeline's own sessions can see the new rows.
    # the tasks run one after another in this server process; move them to a worker queue
    # if uploads get heavy, or if processing has to survive a server restart
    for doc in docs:
        # Linked personal personas rebuild once after the batch. Other uploads retain the
        # document-level rebuild, including sources another request may have just attached.
        background_tasks.add_task(
            _ingest_in_background, doc.id, settings, sessions, embeddings, not personas
        )
    rebuild_trees(personas)
    return docs


# one document plus its status, same visibility rule as the list
@router.get("/{document_id}", response_model=DocumentRead)
async def get_document(document_id: int, current_user: CurrentUser, db: DbSession) -> Document:
    doc = await db.scalar(
        select(Document)
        .options(joinedload(Document.employee))
        .where(Document.id == document_id, visible_to(current_user))
    )
    # same 404 whether it doesn't exist or you can't see it, so ids can't be probed
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return doc


# makes a document public (every signed-in colleague can open it) or private (its owner, the
# person it's about, the people an admin gave access, and admins). admins can change any
# document, executives the ones they uploaded. logged, and a live persona built from it that
# someone who sees it can no longer open is paused (access_changes.py)
@router.patch("/{document_id}", response_model=DocumentRead)
async def update_document(
    document_id: int,
    body: DocumentUpdate,
    current_user: CurrentUser,
    db: DbSession,
    rebuild_trees: RebuildTrees,
) -> Document:
    doc = await db.scalar(
        select(Document)
        .options(joinedload(Document.employee))
        .where(Document.id == document_id, visible_to(current_user))
        .with_for_update(key_share=True, of=Document)
        .execution_options(populate_existing=True)
    )
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    if not can_set_privacy(current_user, doc):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins, and executives for their own uploads, can change this",
        )
    before = doc.confidentiality
    if before == body.confidentiality:
        return doc
    doc.confidentiality = body.confidentiality
    access_log.record(
        db,
        current_user,
        "document.visibility",
        f"Made {doc.title} {body.confidentiality}",
        document_id=doc.id,
        details={"from": before, "to": body.confidentiality},
    )
    personas = await recheck(db, current_user, documents=[doc.id])
    await db.commit()
    rebuild_trees(personas)
    return doc


# sends back the original file
@router.get("/{document_id}/download")
async def download_document(
    document_id: int,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> FileResponse:
    doc = await db.scalar(
        select(Document).where(Document.id == document_id, visible_to(current_user))
    )
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    path = storage.locate(doc.raw_path, settings.storage_path)
    if not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Original file is missing"
        )
    return FileResponse(path, filename=doc.filename, media_type="application/octet-stream")


# removes the row and the original file, and the RAPTOR summaries made from it. the trees of
# the personas built from it are rebuilt after the response
# Only the authenticated uploader can delete the stored document.
@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: int,
    current_user: CurrentUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    rebuild_trees: RebuildTrees,
) -> None:
    doc = await db.scalar(
        select(Document)
        .options(joinedload(Document.employee))
        .where(Document.id == document_id, visible_to(current_user))
    )
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    # you can see it (public or granted) but it's not yours
    if doc.uploaded_by != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="You can't delete this document"
        )

    personas = await remove_stored_document(db, doc, settings, current_user)
    await db.commit()
    rebuild_trees(personas)


# deletes the document in the caller's transaction. returns the personas it was a source of:
# their trees need rebuilding (deps.RebuildTrees), after the caller commits. a persona paused
# only because someone couldn't open this document answers again: a deleted document no longer
# counts (access_changes.py)
async def remove_stored_document(
    db: AsyncSession, doc: Document, settings: Settings, actor: User
) -> list[int]:
    path = storage.locate(doc.raw_path, settings.storage_path)
    personas = list(
        await db.scalars(
            select(PersonaSource.persona_id).where(PersonaSource.document_id == doc.id)
        )
    )
    # the summaries made from it go now: they blend its text, and summaries keep their
    # documents in an array, so nothing cascades to them
    await db.execute(delete(PersonaSummary).where(PersonaSummary.document_ids.contains([doc.id])))
    # sections, chunks, access grants and persona_sources rows go with it (ON DELETE CASCADE)
    await db.delete(doc)
    await db.flush()
    personas += await recheck(db, actor, documents=[doc.id])
    from app.services.coverage_jobs import schedule_employee

    await schedule_employee(db, doc.employee_id, settings, document_id=doc.id)
    await db.execute(update(ContributionCollection).where(
        ContributionCollection.document_ids.contains([doc.id])
    ).values(document_ids=func.array_remove(ContributionCollection.document_ids, doc.id)))
    # only files we stored ourselves get removed. imported documents can point at the
    # original source files (database/README.md), and those must never be deleted
    if storage.is_inside(path, settings.storage_path):
        # file first, commit last: if the file can't be removed the row stays, so a retry works
        # (otherwise "deleted" files would still be sitting on the server)
        try:
            await run_in_threadpool(storage.delete, path)
        except OSError:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Could not delete the file, try again",
            ) from None
    return personas
