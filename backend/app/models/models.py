import enum
import uuid
from datetime import UTC, date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    Computed,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.core.session import Base

EMBEDDING_DIM = 1536


class KnowledgeAssessment(Base):
    __tablename__ = "knowledge_assessments"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True
    )
    scope_key: Mapped[str] = mapped_column(Text, primary_key=True)
    focus_key: Mapped[str] = mapped_column(CHAR(64), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(CHAR(64))
    result: Mapped[dict] = mapped_column(JSONB)


class DocumentEvidence(Base):
    __tablename__ = "document_evidence"

    document_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    content_key: Mapped[str] = mapped_column(CHAR(64), primary_key=True)
    version: Mapped[str] = mapped_column(CHAR(64), primary_key=True)
    facts: Mapped[list] = mapped_column(JSONB)


class ContributionCollection(Base):
    __tablename__ = "contribution_collections"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"))
    interview_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("interviews.interview_id", ondelete="CASCADE"), unique=True
    )
    document_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), default=list)
    __table_args__ = (
        Index("contribution_draft_owner", user_id, unique=True,
              postgresql_where=interview_id.is_(None)),
        Index("contribution_source_ids", document_ids, postgresql_using="gin"),
    )


class CoverageJob(Base):
    __tablename__ = "coverage_jobs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True
    )
    scope_key: Mapped[str] = mapped_column(Text, primary_key=True)
    focus_key: Mapped[str] = mapped_column(CHAR(64), primary_key=True)
    active_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    request: Mapped[dict] = mapped_column(JSONB)
    fingerprint: Mapped[str] = mapped_column(CHAR(64))
    status: Mapped[str] = mapped_column(Text, server_default="queued")
    generation: Mapped[int] = mapped_column(Integer, server_default="1")
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    analyzed: Mapped[int] = mapped_column(Integer, server_default="0")
    lease_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# matches public.users from the alembic baseline migration, same 8 columns and names
class User(Base):
    __tablename__ = "users"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(Text, unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(Text)
    name: Mapped[str | None] = mapped_column(Text, default=None)
    consent: Mapped[bool] = mapped_column(Boolean, default=False)
    discipline: Mapped[str | None] = mapped_column(Text, default=None)
    # admin, executive or user (services/roles.py). admins change it on the admin page
    role: Mapped[str] = mapped_column(Text, default="user", server_default="user")
    date_created: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    # when they left the company, None while they're here. a closed account can't sign in, but
    # everything they uploaded or made stays under their name (services/accounts.py)
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


# matches employees in migrations/sql/0002_ingestion_schema.sql
# an employee is the person whose knowledge gets captured, user_id is their login (if they have one)
class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    full_name: Mapped[str] = mapped_column(Text)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="SET NULL"), unique=True
    )
    discipline: Mapped[str | None] = mapped_column(Text)
    discipline_status: Mapped[str | None] = mapped_column(Text)
    discipline_error: Mapped[str | None] = mapped_column(Text)
    discipline_model: Mapped[str | None] = mapped_column(Text)
    discipline_source_sha: Mapped[str | None] = mapped_column(Text)
    folder_name: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    office: Mapped[str | None] = mapped_column(Text)
    consent: Mapped[bool] = mapped_column(Boolean, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# matches documents in migrations/sql/0002_ingestion_schema.sql
class Document(Base):
    __tablename__ = "documents"
    # read id, status, uploaded_at etc back from postgres on insert
    # (async can't lazy load them later)
    __mapper_args__ = {"eager_defaults": True}

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    employee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employees.id"), index=True)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="SET NULL"), index=True
    )
    filename: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    project_no: Mapped[str | None] = mapped_column(Text, index=True)
    sha256: Mapped[str | None] = mapped_column(CHAR(64))
    source_path: Mapped[str | None] = mapped_column(Text)
    silver_uri: Mapped[str | None] = mapped_column(Text)
    doc_type: Mapped[str | None] = mapped_column(Text)
    doc_date: Mapped[date | None] = mapped_column(Date)
    searchable: Mapped[bool] = mapped_column(Boolean, server_default="true")
    fields: Mapped[dict] = mapped_column(JSONB, server_default="{}")
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, server_default="{}")
    embedding_model: Mapped[str | None] = mapped_column(Text)
    pipeline_version: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    source_system: Mapped[str | None] = mapped_column(Text)
    raw_path: Mapped[str] = mapped_column(Text)
    confidentiality: Mapped[str] = mapped_column(Text, server_default="private")
    status: Mapped[str] = mapped_column(Text, server_default="uploaded")
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)

    # lets routes use doc.employee, load it with joinedload since async can't lazy load
    employee: Mapped[Employee] = relationship()


# matches sections in migrations/sql/0002_ingestion_schema.sql
# one heading's text, what the chat model reads and citations point to
class Section(Base):
    __tablename__ = "sections"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    document_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    # position in the document, unique per document
    ordinal: Mapped[int] = mapped_column(Integer)
    heading: Mapped[str] = mapped_column(Text)
    page_start: Mapped[int | None] = mapped_column(Integer)
    page_end: Mapped[int | None] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)

    # passive_deletes: the database cascade removes the chunks, they don't need loading first
    chunks: Mapped[list["Chunk"]] = relationship(
        order_by="Chunk.ordinal", cascade="all, delete-orphan", passive_deletes=True, lazy="raise"
    )


# matches chunks in migrations/sql/0002_ingestion_schema.sql, the part of a section that
# search matches.
class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    section_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("sections.id", ondelete="CASCADE"), index=True
    )
    # position in the section, unique per section
    ordinal: Mapped[int] = mapped_column(Integer)
    page_start: Mapped[int | None] = mapped_column(Integer)
    page_end: Mapped[int | None] = mapped_column(Integer)
    context_header: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    # the words keyword search matches. postgres fills it in, so inserts leave it out;
    # deferred: only loaded when a query asks for it
    tsv: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('english'::regconfig, context_header || ' ' || content)"),
        deferred=True,
    )


# matches document_access (explicit read grants). only admins give and remove them
# (routes/admin.py)
class DocumentAccess(Base):
    __tablename__ = "document_access"

    document_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True
    )
    granted_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="SET NULL")
    )
    # empty for grants made before the admin page (20261202_admin_access)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# matches ingestion_jobs from the 20261105_ingestion migration, one processing run per row
class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    document_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="CASCADE")
    )
    step: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="queued")
    attempt: Mapped[int] = mapped_column(Integer, server_default="1")
    pipeline_version: Mapped[str | None] = mapped_column(Text)
    embedding_model: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# matches ingestion_failures from the 20261105_ingestion migration, kept as history
class IngestionFailure(Base):
    __tablename__ = "ingestion_failures"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    job_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("ingestion_jobs.id", ondelete="CASCADE")
    )
    document_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="CASCADE")
    )
    step: Mapped[str] = mapped_column(Text)
    error: Mapped[str] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSONB, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


def pg_enum(enum_class: type[enum.StrEnum], name: str) -> Enum:
    """A column of a postgres enum type made by a migration. Stores the lowercase values,
    not the member names."""
    return Enum(
        enum_class,
        name=name,
        values_callable=lambda e: [m.value for m in e],
        create_type=False,
    )


# matches the interview_status enum type from the 20261116_interview_status_enum migration
class InterviewStatus(enum.StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


# matches the interview_persona_target enum type from the 20261128_interview_persona migration:
# whether an interview feeds the interviewee's own persona or the one for their role
class InterviewPersonaTarget(enum.StrEnum):
    INDIVIDUAL = "individual"
    ROLE = "role"


# matches interviews from the 20261105_interviews and 20261106_interview_sessions migrations
class Interview(Base):
    elapsed_ms: Mapped[int] = mapped_column(BigInteger, server_default="0")
    active_since: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    @property
    def clock_ms(self) -> int:
        return self.elapsed_ms

    __tablename__ = "interviews"
    # read created_at, updated_at, status etc back from postgres on insert
    # (async can't lazy load them later)
    __mapper_args__ = {"eager_defaults": True}

    interview_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="CASCADE")
    )
    # the employee profile whose knowledge this captures, the same id documents point at.
    # null for old interviews whose user had no profile until the interview is confirmed
    employee_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("employees.id", ondelete="SET NULL"), index=True
    )
    target_persona: Mapped[str | None] = mapped_column(Text)
    subject: Mapped[str | None] = mapped_column(Text)
    # the interviewee's job role
    role: Mapped[str | None] = mapped_column(Text)
    status: Mapped[InterviewStatus] = mapped_column(
        pg_enum(InterviewStatus, "interview_status"),
        server_default=InterviewStatus.IN_PROGRESS.value,
    )
    topics: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    # index into topics of the topic being covered now
    current_topic: Mapped[int] = mapped_column(Integer, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    document_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="SET NULL"), unique=True
    )
    # the interview agent's next question, and its summary once the interview is over
    next_question: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[list[dict] | None] = mapped_column(JSONB)
    # the persona the confirmed transcript is built into (see services/persona_builder)
    persona_target: Mapped[InterviewPersonaTarget] = mapped_column(
        pg_enum(InterviewPersonaTarget, "interview_persona_target"),
        server_default=InterviewPersonaTarget.INDIVIDUAL.value,
    )
    persona_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("personas.id", ondelete="SET NULL"), index=True
    )
    # building, drafted, deferred or failed. null until the transcript is confirmed
    persona_status: Mapped[str | None] = mapped_column(Text)
    persona_error: Mapped[str | None] = mapped_column(Text)

    # oldest first. never lazy loaded (async can't), load it with selectinload.
    # passive_deletes: the database cascade removes the turns, they don't need loading first
    turns: Mapped[list["InterviewTurnRow"]] = relationship(
        order_by="InterviewTurnRow.id",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )


# matches interview_turns from the 20261107_interview_turns migration, one question/answer per
# row. "Row" so it doesn't clash with the InterviewTurn request schema
class InterviewTurnRow(Base):
    __tablename__ = "interview_turns"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    interview_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("interviews.interview_id", ondelete="CASCADE")
    )
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    # index into interviews.topics. null for turns split out of old transcripts
    topic: Mapped[int | None] = mapped_column(Integer)
    asked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ChatProject(Base):
    __tablename__ = "chat_projects"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(Text)


# One saved chat per row. Analytics also reads these conversations and their messages.
class ChatConversation(Base):
    __tablename__ = "chat_conversations"

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chat_projects.id", ondelete="SET NULL"), index=True
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    # the persona the chat was with. null for older chats and chats with no persona
    persona_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("personas.id", ondelete="SET NULL"), index=True
    )
    message_count: Mapped[int] = mapped_column(Integer, server_default="0")
    usage_ms: Mapped[int] = mapped_column(BigInteger, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# matches chat_messages. "Row" so it doesn't clash with the ChatMessage request schema
class ChatMessageRow(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("chat_conversations.id", ondelete="CASCADE")
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, unique=True)
    role: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    document_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), server_default="{}")
    sources: Mapped[list[dict]] = mapped_column(JSONB, server_default="[]")
    topic: Mapped[str | None] = mapped_column(Text)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    usage_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ----personas----
# matches the 20261117_personas migration. a persona is what colleagues chat with: one
# person ("individual") or a group of contributors ("team", e.g. a sector). it answers only
# from its approved sources, as its published revision


class PersonaKind(enum.StrEnum):
    INDIVIDUAL = "individual"
    TEAM = "team"


class PersonaVisibility(enum.StrEnum):
    # only people with a grant (plus the owner, contributors and admins)
    PRIVATE = "private"
    # every signed-in colleague
    PUBLIC = "public"


class PersonaReviewStatus(enum.StrEnum):
    DRAFT = "draft"  # being edited
    IN_REVIEW = "in_review"  # sent to the contributors
    APPROVED = "approved"  # may be published
    REJECTED = "rejected"  # sent back, the next edit starts a new draft


class Persona(Base):
    __tablename__ = "personas"
    # read the defaults back from postgres on insert (async can't lazy load them later)
    __mapper_args__ = {"eager_defaults": True}
    __table_args__ = (
        # the published revision is always one of this persona's own. use_alter: the two
        # tables point at each other, the migration adds this one after both exist
        ForeignKeyConstraint(
            ["id", "published_revision_id"],
            ["persona_revisions.persona_id", "persona_revisions.id"],
            name="personas_published_revision_fkey",
            use_alter=True,
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[PersonaKind] = mapped_column(
        pg_enum(PersonaKind, "persona_kind"), server_default=PersonaKind.INDIVIDUAL.value
    )
    description: Mapped[str | None] = mapped_column(Text)
    # who manages it (sharing, publishing). the person themselves for an individual persona
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="SET NULL"), index=True
    )
    visibility: Mapped[PersonaVisibility] = mapped_column(
        pg_enum(PersonaVisibility, "persona_visibility"),
        server_default=PersonaVisibility.PRIVATE.value,
    )
    # the revision colleagues chat with. both null while the persona is still a draft
    published_revision_id: Mapped[int | None] = mapped_column(BigInteger)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # the interview role a role persona was made for (services/persona_builder). role interviews
    # only join the persona with their role here, never one that merely has the same name
    role_key: Mapped[str | None] = mapped_column(Text)
    # when the RAPTOR tree in place read its sources (raptor.py): a rebuild that read them
    # earlier never replaces it. null until the first tree is saved
    tree_read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # starter questions for a new chat (services/persona_questions.py), and a fingerprint of
    # what they were written from, so they're rewritten when any of it changes
    suggested_questions: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    suggested_for: Mapped[str | None] = mapped_column(Text)
    # set while a published persona can't answer: an access change left someone who'd see it
    # unable to open one of the sources its live version was built from (access_changes.py).
    # cleared once they can again, or when it's published again
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# the employees whose knowledge a persona is built from (two or more for a team persona)
class PersonaContributor(Base):
    __tablename__ = "persona_contributors"

    persona_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("personas.id", ondelete="CASCADE"), primary_key=True
    )
    employee_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("employees.id", ondelete="CASCADE"), primary_key=True, index=True
    )


# the approved documents a persona answers from, each one at most once per persona
class PersonaSource(Base):
    __tablename__ = "persona_sources"

    persona_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("personas.id", ondelete="CASCADE"), primary_key=True
    )
    document_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True, index=True
    )


# one version of a persona's profile, numbered 1, 2, 3... per persona. only one can be open
# (draft or in_review) at a time; older ones are kept so publishing never changes history
class PersonaRevision(Base):
    __tablename__ = "persona_revisions"
    __mapper_args__ = {"eager_defaults": True}

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    persona_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("personas.id", ondelete="CASCADE")
    )
    number: Mapped[int] = mapped_column(Integer)
    status: Mapped[PersonaReviewStatus] = mapped_column(
        pg_enum(PersonaReviewStatus, "persona_review_status"),
        server_default=PersonaReviewStatus.DRAFT.value,
    )
    # the documents its text was built from (persona_draft.py, 20261129_revision_sources): set
    # when it's generated, kept through edits. it only goes live, and is only shown, to people
    # who can open all of them (persona_access.built_for_its_audience)
    source_document_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), server_default="{}")
    # what the persona answers as: its instructions and summary of the person
    profile: Mapped[str] = mapped_column(Text, server_default="")
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # set when it's sent for review
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # set when it's approved or rejected
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(Text)


# one node of a persona's RAPTOR tree (20261128_persona_summaries): a summary of a cluster of
# its sources' chunks (level 1) or of lower summaries (level 2 and up)
class PersonaSummary(Base):
    __tablename__ = "persona_summaries"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    persona_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("personas.id", ondelete="CASCADE"), index=True
    )
    level: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    # every document it's built from, so search can check the reader may open all of them
    document_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger))
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM))
    embedding_model: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# named colleagues allowed to chat with a private persona. revoking deletes the row. a grant
# never opens the documents behind it, those keep their own access rules
class PersonaGrant(Base):
    __tablename__ = "persona_grants"

    persona_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("personas.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True, index=True
    )
    granted_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.user_id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# one change of who can see or do what (services/access_log.py), shown on the admin page. it
# keeps names and titles as they were, so the history still reads after something is deleted:
# the ids aren't foreign keys
class AccessLog(Base):
    __tablename__ = "access_log"
    __mapper_args__ = {"eager_defaults": True}

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # who made the change. null for the command line, or a change the app made itself
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    actor: Mapped[str] = mapped_column(Text)  # their name or email at the time
    action: Mapped[str] = mapped_column(Text)  # what happened, one of access_log.Action
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    document_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
    persona_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
    summary: Mapped[str] = mapped_column(Text)  # one line saying what changed, as it was then
    details: Mapped[dict] = mapped_column(JSONB, server_default="{}")
