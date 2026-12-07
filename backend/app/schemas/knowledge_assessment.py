"""Contracts for advisory document coverage, independent of ingestion readiness."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

Readiness = Literal["enough", "more_information", "unable_to_assess"]

Dimension = Literal["knowledge", "example", "reasoning", "outcome"]


class AssessmentRequest(BaseModel):
    employee_id: int | None = Field(default=None, ge=1, le=2**63 - 1)
    persona_id: int | None = Field(default=None, ge=1, le=2**63 - 1)
    contribution: bool = False
    collection_id: UUID | None = None
    interview_id: UUID | None = None
    combined: bool = False
    role: str = Field(default="", max_length=200)
    focus: str = Field(default="", max_length=500)
    topics: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("role", "focus")
    @classmethod
    def clean_text(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Text cannot contain NUL characters")
        return value.strip()

    @field_validator("topics")
    @classmethod
    def clean_topics(cls, values: list[str]) -> list[str]:
        values = list(dict.fromkeys(v.strip() for v in values))
        if any(not v or len(v) > 200 or "\x00" in v for v in values):
            raise ValueError("Topics must contain 1–200 characters")
        return values

    @model_validator(mode="after")
    def one_scope(self):
        if self.combined and not self.interview_id:
            raise ValueError("A combined assessment requires an interview")
        if self.contribution and (self.employee_id or self.persona_id):
            raise ValueError("A contribution has its own source collection")
        if (self.interview_id or self.collection_id) and not self.contribution:
            raise ValueError("Select a contribution for this interview or collection")
        if self.employee_id is not None and self.persona_id is not None:
            raise ValueError("Choose an employee or a persona, not both")
        if self.role or self.focus or self.topics:
            raise ValueError(
                "Assessment focus is automatic; custom role, focus and topics are disabled"
            )
        return self


class Evidence(BaseModel):
    section_id: int
    quote: str = Field(max_length=600)
    dimensions: list[Dimension] = Field(max_length=4)


class SourceEvidence(Evidence):
    document_id: int
    filename: str
    heading: str
    page: int | None
    source_kind: Literal["document", "interview"]


class TopicCoverage(BaseModel):
    topic: str
    status: Literal["missing", "partial", "well_supported"]
    dimensions: list[Dimension]
    evidence: list[SourceEvidence]


class Suggestion(BaseModel):
    topic: str = Field(max_length=100)
    gap: str = Field(max_length=600)
    document_type: str = Field(max_length=120)
    information: str = Field(max_length=600)


class CoverageSignal(BaseModel):
    status: Literal["missing", "partial", "supported"]
    explanation: str = Field(min_length=1, max_length=600)


class CoverageSignals(BaseModel):
    experience: CoverageSignal
    reasoning: CoverageSignal
    outcomes: CoverageSignal


class AssessmentResult(BaseModel):
    signals: CoverageSignals | None = None
    readiness: Readiness = "unable_to_assess"
    readiness_reason: str = "Interview readiness has not been assessed."
    mode: Literal["ai"] = "ai"
    overall: Literal["needs_information", "starting_point", "well_covered"]
    preliminary: bool
    incomplete: bool
    topics: list[TopicCoverage]
    suggestions: list[Suggestion]
    assessed_at: datetime


class AssessmentState(BaseModel):
    state: Literal["not_checked", "queued", "running", "current", "failed"]
    scope_label: str
    eligible: int
    pending: int
    failed: int
    unavailable: int
    result: AssessmentResult | None = None
    analyzed: int = 0
    message: str | None = None


class QuickSuggestions(BaseModel):
    signals: CoverageSignals
    readiness: Readiness
    readiness_reason: str = Field(
        min_length=1, description="Summarize the verdict in one or two complete sentences."
    )
    suggestions: list[Suggestion] = Field(max_length=3)

    @field_validator("readiness_reason")
    @classmethod
    def require_complete_summary(cls, value: str) -> str:
        summary = value.strip()
        ending = summary.rstrip("\"'”’)]")
        if not ending.endswith((".", "!", "?")) or ending.endswith("..."):
            raise ValueError("The assessment summary must end with a complete sentence")
        return summary
