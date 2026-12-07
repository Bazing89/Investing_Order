"""Fills a document's employees row (name, title, office, discipline) from a persona profile.

See EmployeeExtraction.md. Only persona profiles are read: emails, transcripts and other
documents mention many people, so they never change the row. pipeline.ingest_document calls
profile_info after loading, and pipeline.save writes the result with update_employee in the
same transaction as the chunks.
"""

import re
from collections.abc import Iterable
from pathlib import PurePosixPath

from langchain_core.documents import Document as LCDocument
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Employee

# recorded in employees.discipline_model: these are rules, not a model call
RULES = "rules"
# labels the persona profiles use, in order of preference
NAME_LABELS = ("name", "full name")
TITLE_LABELS = ("title", "position", "role")
OFFICE_LABELS = ("office", "home office", "base", "location")
DISCIPLINE_LABELS = ("discipline",)
# looked for in the title when a profile has no discipline line
DISCIPLINES = (
    "geotechnical",
    "environmental",
    "structural",
    "civil",
    "transportation",
    "water resources",
    "survey",
    "geology",
    # non-technical seniors (bd, regional ops) still need a discipline to filter on
    "business development",
    "operations",
)
PROFILE_MARKERS = ("persona_profile", "personal_portfolio", "personal_profile")
# the rest of a table header line and the |---|---| under it
HEADER_RULE = re.compile(r"[^\n]*\n\s*\|\s*:?-{3,}")
# "Parsippany, NJ (PAR)" → "Parsippany, NJ", "Connecticut office" → "Connecticut"
OFFICE_NOISE = re.compile(r"\s*\([^)]*\)|\s+office\s*$", re.IGNORECASE)
# "| Region | Midwest (home office: Chicago; heavy travel …) |" → "Chicago"
HOME_OFFICE_ASIDE = re.compile(r"home office:\s*([^;)|\n]+)", re.IGNORECASE)


class EmployeeInfo(BaseModel):
    """What a profile says about the person it profiles. None means not found."""

    full_name: str | None = Field(None, description="Full name, without credentials such as PE")
    title: str | None = Field(None, description="Job title, e.g. Senior Principal")
    office: str | None = Field(None, description="Office or city, e.g. Parsippany, NJ")
    discipline: str | None = Field(None, description="Discipline in lowercase, e.g. civil")

    # a blank value means "not found", it must never overwrite a real one
    @field_validator("*", mode="before")
    @classmethod
    def blank_is_none(cls, value: object) -> object:
        if isinstance(value, str):
            return value.replace("*", "").strip() or None
        return value

    # "Jane Doe, PE" / "Robert Reynolds — goes by Bob" / "Dr. Sarah Mitchell" → just the name
    @field_validator("full_name")
    @classmethod
    def just_the_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        name = re.split(r",|\s[—–(]", value)[0]
        return (
            re.sub(r"^(?:dr|mr|mrs|ms|prof)\.?\s+", "", name, flags=re.IGNORECASE).strip() or None
        )

    @field_validator("discipline")
    @classmethod
    def lowercase(cls, value: str | None) -> str | None:
        return value.lower() if value else value


def is_profile(source: str) -> bool:
    """Whether the uploaded file name marks a persona profile.

    A leading number only sets the order in its folder, and the words can come either way
    round: "persona_profile_jane_doe.md", "Bob_Reynolds_Persona_Profile.md",
    "00_Persona_Profile_Karen_Walsh.md".
    """
    stem = PurePosixPath(source).stem.lower().replace(" ", "_").replace("-", "_")
    name = re.sub(r"^[\d_]+", "", stem)
    return name in {"profile", "portfolio"} or any(m in name for m in PROFILE_MARKERS)


def labelled(text: str, labels: Iterable[str]) -> str | None:
    """The value of the first label found, as `| Title | value |` or `**Title:** value`."""
    for label in labels:
        name = re.escape(label)
        pattern = rf"^\s*(?:\|\s*{name}\s*\||\**{name}\**\s*:\**)\s*([^|\n]+)"
        for match in re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE):
            # a table header ("| Name | Role |" over the cast list) names columns, not values
            if not HEADER_RULE.match(text, match.end()):
                return match[1]
    return None


def discipline_in(title: str | None) -> str | None:
    if not title:
        return None
    lowered = title.lower()
    return next((d for d in DISCIPLINES if re.search(rf"\b{d}\b", lowered)), None)


def from_profile(text: str) -> EmployeeInfo:
    """Reads the labelled lines of a persona profile's text."""
    title = labelled(text, TITLE_LABELS)
    office = labelled(text, OFFICE_LABELS)
    if office is None and (aside := HOME_OFFICE_ASIDE.search(text)):
        office = aside[1]
    return EmployeeInfo(
        full_name=labelled(text, NAME_LABELS),
        title=title,
        office=OFFICE_NOISE.sub("", office) if office else None,
        discipline=labelled(text, DISCIPLINE_LABELS) or discipline_in(title),
    )


def profile_info(source: str, pages: list[LCDocument]) -> EmployeeInfo | None:
    """What the profile says, or None when the file isn't a persona profile."""
    # other documents use the same labels for other things (a doc's "| Title |" row)
    if not is_profile(source):
        return None
    return from_profile("\n\n".join(page.page_content for page in pages))


def name_tokens(name: str) -> set[str]:
    return set(re.findall(r"[a-z]+", name.lower()))


def merge_name(current: str, found: str, *, linked: bool) -> str | None:
    """The name to keep, or None when the profile names someone else."""
    # placeholder from upload (documents._target_employee falls back to the email)
    if "@" in current or not current.strip():
        return found
    # same person: keep the fuller name ("Jane" → "Jane Doe")
    if name_tokens(current) <= name_tokens(found):
        return found
    if name_tokens(found) <= name_tokens(current):
        return current
    # a different name: never rename a profile someone logs in to
    return None if linked else found


async def update_employee(db: AsyncSession, employee_id: int, info: EmployeeInfo) -> str | None:
    """Writes the profile onto the document's own employee.

    Returns:
        The found name when it belongs to someone other than the employee who logs in to
        the row, so the caller can keep it on the document instead.
    """
    # locked, so two jobs writing the same profile can't interleave
    employee = await db.get(Employee, employee_id, with_for_update=True)
    if employee is None:
        return None
    # a profile of someone else says nothing about this row: writing its title or office
    # here would mix two people (one user's row ended up with two personas' fields)
    if info.full_name:
        name = merge_name(employee.full_name, info.full_name, linked=employee.user_id is not None)
        if name is None:
            return info.full_name
        employee.full_name = name
    # the profile is the source of truth: what it says replaces what's there, a field it
    # doesn't mention keeps its value
    if info.title:
        employee.title = info.title
    if info.office:
        employee.office = info.office
    if info.discipline:
        employee.discipline = info.discipline
        employee.discipline_status = "complete"
        employee.discipline_model = RULES
        employee.discipline_error = None
    return None
