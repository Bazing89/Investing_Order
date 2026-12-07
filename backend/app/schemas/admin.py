"""Request and response bodies for the admin page (routes/admin.py) and for changing a
document's privacy (PATCH /api/documents/{id})."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.schemas import Availability, DocumentRead, UserBrief
from app.services.roles import Role

Confidentiality = Literal["public", "private"]


# ----people----


# one account on the admin page
class AdminUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    email: str
    name: str | None
    role: Role
    date_created: datetime
    left_at: datetime | None  # when they left the company, None while their account is open


# response for GET /api/admin/users
class AdminUserPage(BaseModel):
    items: list[AdminUser]
    total: int


# body for PUT /api/admin/users/{id}/role
class RoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role


# body for PUT /api/admin/users/{id}/account: false closes it (they left the company), true
# opens it again
class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    active: bool


class GrantedDocument(BaseModel):
    id: int
    title: str
    filename: str
    granted_at: datetime | None  # null for grants older than the admin page
    granted_by: str | None  # their name or email, null for grants older than the admin page


class GrantedPersona(BaseModel):
    id: int
    name: str
    granted_at: datetime
    granted_by: str | None


# response for GET /api/admin/users/{id}/access: what was shared with them by name. what their
# role or their own uploads open isn't listed, only the grants an admin can take back
class UserAccess(BaseModel):
    user: AdminUser
    documents: list[GrantedDocument]
    personas: list[GrantedPersona]


# ----documents----


# body for PATCH /api/documents/{id}
class DocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confidentiality: Confidentiality


# one document on the admin page, with who uploaded it (its owner) and how many people were
# given access to it
class AdminDocument(DocumentRead):
    uploader: UserBrief | None
    grant_count: int


# response for GET /api/admin/documents
class AdminDocumentPage(BaseModel):
    items: list[AdminDocument]
    total: int


class DocumentGrant(UserBrief):
    granted_at: datetime | None  # null for grants older than the admin page
    granted_by: str | None


# response for GET and PUT /api/admin/documents/{id}/access
class DocumentAccessRead(BaseModel):
    document_id: int
    confidentiality: str
    users: list[DocumentGrant]


# body for PUT /api/admin/documents/{id}/access: everyone who should have a grant. the list
# replaces the current one
class DocumentAccessUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_ids: list[uuid.UUID] = Field(default_factory=list, max_length=500)


# ----personas----


# one persona on the admin page
class AdminPersona(BaseModel):
    id: int
    name: str
    kind: Literal["individual", "team"]
    published: bool
    paused: bool  # published, but not answering until an access problem is fixed
    availability: Availability
    grant_count: int  # colleagues it's shared with by name
    owner: UserBrief | None
    contributors: list[str]  # the people it's built from


# response for GET /api/admin/personas
class AdminPersonaPage(BaseModel):
    items: list[AdminPersona]
    total: int


# a document a persona's version was built from that some of the people who'd see the persona
# can't open
class BlockingDocument(BaseModel):
    id: int
    title: str
    confidentiality: str
    missing: list[UserBrief]  # who can't open it. empty when the persona is shared with everyone


# response for GET /api/admin/personas/{id}/blockers and POST .../grant-sources: what stops
# the version from going (or staying) live for its audience
class PersonaBlockers(BaseModel):
    persona_id: int
    revision: int | None  # the version checked: the live one, otherwise the newest
    # shared with everyone (or with nobody yet): only public documents work, so the fix is to
    # make each one public or to narrow who it's shared with, not grants
    everyone: bool
    documents: list[BlockingDocument]


# ----the access log----


class AccessLogEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    actor: str
    action: str
    summary: str
    target_user_id: uuid.UUID | None
    document_id: int | None
    persona_id: int | None
    details: dict


# response for GET /api/admin/log, newest first. pass next_before as ?before= for the next page
class AccessLogPage(BaseModel):
    items: list[AccessLogEntry]
    next_before: int | None
