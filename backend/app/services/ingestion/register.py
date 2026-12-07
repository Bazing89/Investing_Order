"""Which employee an upload's files go on, read from the persona profile among them.

See "Registration" in EmployeeExtraction.md. A portfolio is about the persona, not the person
uploading it, so a group holding a persona profile goes on an employee with the profile's
name, one no login is linked to. The uploader stays on documents.uploaded_by, which is what
lets them see and manage those documents (document_access.visible_to).
"""

import shutil
import tempfile
from pathlib import Path

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, Employee, User
from app.services.archive import Entry
from app.services.ingestion.employee import from_profile, is_profile, name_tokens
from app.services.ingestion.loader import LoadError, to_markdown
from app.services.roles import is_admin


class RegistrationError(Exception):
    """The upload can't be assigned. The message is safe to show the user."""


class NameTakenError(Exception):
    """Another employee already has the name. The message is safe to show the user."""


def _name_lock(name: str):
    # one lock per name, shared by persona uploads and interview starts, so two requests
    # can't both see a name as free. released when the transaction ends
    return select(func.pg_advisory_xact_lock(func.hashtext(f"persona:{name.lower()}")))


def _normalized(column):
    # compare names the way InterviewStart.clean_name stores them: trimmed, single spaced,
    # any case
    return func.lower(func.regexp_replace(func.btrim(column), r"\s+", " ", "g"))


async def name_employee(db: AsyncSession, employee: Employee, name: str) -> None:
    """Gives your employee profile this name, unless another employee already has it.

    Raises:
        NameTakenError: If any other employee row has the same name.
    """
    name = " ".join(name.split())
    await db.execute(_name_lock(name))
    taken = await db.scalar(
        select(Employee.id)
        .where(_normalized(Employee.full_name) == name.lower(), Employee.id != employee.id)
        .limit(1)
    )
    if taken is not None:
        raise NameTakenError(
            f"An employee named {name} already exists. "
            "Add a middle initial or another detail so your name is unique"
        )
    employee.full_name = name


def profile_name(entry: Entry, max_bytes: int) -> str | None:
    """The labelled full name in a persona profile, or None if it has none or can't be read.

    Plain blocking io (the route calls it in a thread). The loader needs a file with the
    right suffix, so the profile is copied to a temporary one first.
    """
    text = profile_text(entry, max_bytes)
    return from_profile(text).full_name if text else None


def profile_text(entry: Entry, max_bytes: int) -> str | None:
    """Read a portfolio profile as source content, without running any instructions in it."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"profile{Path(entry.name).suffix.lower()}"
        source = entry.open()
        try:
            with path.open("wb") as out:
                shutil.copyfileobj(source, out)
        finally:
            if entry.from_zip:
                source.close()
        # too large: storage.save turns it down with a 413 later
        if path.stat().st_size > max_bytes:
            return None
        try:
            return to_markdown(path, entry.name)
        except LoadError:
            return None  # ingestion reports the damaged file on the document


def same_person(a: str, b: str) -> bool:
    # "Jane" and "Jane Doe" are the same person, the email placeholder is nobody
    if "@" in a or "@" in b:
        return False
    ta, tb = name_tokens(a), name_tokens(b)
    return bool(ta and tb) and (ta <= tb or tb <= ta)


async def persona_employee(db: AsyncSession, user: User, name: str) -> Employee:
    """The employee a profile with this name goes on, made the first time.

    Your own row when the profile is about you, else an unlinked employee of that name: one
    you uploaded to before (any one, for an admin), or a new one.
    """
    own = await db.scalar(select(Employee).where(Employee.user_id == user.user_id))
    if own is None and same_person(user.name or "", name):
        # A portfolio can be your first upload. Create the linked profile before
        # looking for an unlinked persona, just as an ordinary first upload does.
        # Serialize first-profile creation with interview starts and other portfolios.
        await db.execute(select(User.user_id).where(User.user_id == user.user_id).with_for_update())
        own = await db.scalar(select(Employee).where(Employee.user_id == user.user_id))
        if own is None:
            own = Employee(full_name=user.name.strip(), user_id=user.user_id)
            db.add(own)
            await db.flush()
    if own is not None and same_person(own.full_name, name):
        return own
    # two uploads of the same new persona at once would otherwise make two employees
    await db.execute(_name_lock(name))
    query = select(Employee).where(
        Employee.user_id.is_(None), func.lower(Employee.full_name) == name.lower()
    )
    if not is_admin(user):
        # never put files on a persona someone else uploaded
        query = query.where(
            exists().where(
                Document.employee_id == Employee.id, Document.uploaded_by == user.user_id
            )
        )
    employee = await db.scalar(query.order_by(Employee.id).limit(1))
    if employee is None:
        employee = Employee(full_name=name)
        db.add(employee)
        await db.flush()  # for its id, which names the uploads folder
    return employee


def profile_names(entries: list[Entry], names: dict[int, str | None]) -> dict[str, str]:
    """The persona of each group that holds a profile.

    Args:
        names: profile_name of each profile entry, keyed by its index in entries.

    Raises:
        RegistrationError: If one group holds profiles of different people.
    """
    found: dict[str, list[str]] = {}
    for index, name in names.items():
        if name:
            found.setdefault(entries[index].group, []).append(name)
    personas = {}
    for group, group_names in found.items():
        # the fullest spelling: "Jane" and "Jane Doe" are one person
        fullest = max(group_names, key=lambda n: len(name_tokens(n)))
        if not all(same_person(fullest, n) for n in group_names):
            where = group or "the upload"
            raise RegistrationError(
                f"{where}: profiles for more than one person. "
                "Upload each portfolio in its own folder or zip"
            )
        personas[group] = fullest
    return personas


def profile_entries(entries: list[Entry]) -> list[int]:
    """Indexes of the entries that are persona profiles, by file name."""
    return [i for i, entry in enumerate(entries) if is_profile(entry.name)]
