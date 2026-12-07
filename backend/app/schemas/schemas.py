import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.core.config import get_settings
from app.models.models import InterviewPersonaTarget, InterviewStatus, PersonaKind

# ----auth----
# request and response bodies for endpoints: /api/auth/register, /api/auth/login and /api/users/me


# body for endpoint: /api/auth/register
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str | None = Field(default=None, max_length=255)


# body for endpoint: /api/auth/login
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# response for endpoints: /api/auth/register and /api/users/me
# the password hash never leaves the backend
class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    email: EmailStr
    name: str | None
    role: str | None
    date_created: datetime
    # their own employee profile, only filled in by GET /api/users/me
    employee_id: int | None = None


# response for endpoint: /api/auth/login
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ----chat----
# request body for endpoint: /api/chat
# the reply streams back as events, so it has no response schema


# one message in the conversation for endpoint: /api/chat
class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=20000, pattern=r"\S")

    # postgres text can't hold a NUL character, so it would crash the save and search
    @field_validator("content")
    @classmethod
    def no_nul(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Messages can't contain NUL characters")
        return value


# body for endpoint: /api/chat
class ChatRequest(BaseModel):
    # the last message is the new question. the frontend sends the whole chat, but the backend
    # only passes the last few earlier messages on (from the database for saved chats), so a
    # long chat must not be rejected here
    messages: list[ChatMessage] = Field(min_length=1, max_length=1000)
    # bounded to postgres bigint, a bigger id would crash the query instead of a 422
    document_ids: list[Annotated[int, Field(ge=1, le=2**63 - 1)]] = Field(
        default_factory=list, max_length=10
    )
    # the persona to search, None searches every document the user may read
    employee_id: int | None = Field(default=None, ge=1, le=2**63 - 1)
    # a persona from GET /api/personas: search only its approved sources (wins over
    # employee_id). 404 if you can't see it
    persona_id: int | None = Field(default=None, ge=1, le=2**63 - 1)
    regenerate_message_id: uuid.UUID | None = None
    # the same id for every turn of one chat, so analytics can count conversations
    conversation_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def last_message_is_question(self):
        if self.messages[-1].role != "user":
            raise ValueError("The last message must be from the user")
        return self


# ----documents----
# response bodies for endpoints: /api/documents


# the employee a document belongs to, nested inside DocumentRead
class EmployeeSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    discipline: str | None
    title: str | None


# the pipeline has 9 internal statuses, the frontend only needs these 4 (wireframe p.15, p.29)
PUBLIC_STATUS = {
    "uploaded": "uploaded",
    "registered": "uploaded",
    "on_hold": "uploaded",
    "processing": "processing",
    "cleaned": "processing",
    "enriched": "processing",
    "indexed": "ready",
    "failed": "failed",
    "excluded": "failed",
}


# response for endpoints: /api/documents (list and upload) and /api/documents/{id}
# raw_path stays out on purpose, the server's file layout isn't the client's business
class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    title: str
    project_no: str | None
    doc_type: str | None
    doc_date: date | None
    confidentiality: str
    status: Literal["uploaded", "processing", "ready", "failed"]
    error: str | None
    uploaded_at: datetime
    indexed_at: datetime | None
    uploaded_by: uuid.UUID | None
    # "<zip name>/<path inside it>" for a file that came out of a zip, None for a plain
    # upload. lets the documents page group a zip's files under the zip they came from
    source_path: str | None = None
    employee: EmployeeSummary

    @field_validator("status", mode="before")
    @classmethod
    def simplify_status(cls, value: str) -> str:
        return PUBLIC_STATUS.get(value, "processing")


# ----personas----
# response body for endpoint: GET /api/personas (the others return PersonaDetail below)
# the source counts only include documents the caller may read, so a persona shared with
# you never reveals how many private files are behind it
class PersonaRead(BaseModel):
    id: int
    name: str
    kind: Literal["individual", "team"]
    description: str | None
    visibility: Literal["private", "public"]
    published: bool  # false = draft, only the owner, contributors and admins see it
    published_at: datetime | None
    # published, but not answering until an access problem is fixed (access_changes.py)
    paused: bool = False
    contributors: list[EmployeeSummary]
    source_count: int
    indexed_count: int  # sources the chat can already search
    ready: bool  # at least one searchable source, so questions can be answered
    updated_at: datetime  # send it back with an edit, so one made from a stale page is a 409
    can_manage: bool  # owner or admin: may share, edit and publish it
    # may approve or reject its drafts: an admin or one of its contributors, but its owner only
    # when it's a persona of nobody but themselves
    can_review: bool
    # may make it available and choose who can consult it: whoever can manage it, and the
    # people it's built from
    can_share: bool


# response body for endpoints: GET /api/personas/{id} and the ones that change a persona.
# the directory leaves the profile out, so its size doesn't grow with every long profile
class PersonaDetail(PersonaRead):
    # the published profile colleagues chat with. None until it's published, and it stays
    # the same while a new draft is edited
    profile: str | None


# the same text checks the interview schemas use (_no_nul and _not_blank, further down this
# file). the lambdas look them up when a request is checked, so they can stay where they are
NoNul = AfterValidator(lambda value: _no_nul(value))
NotBlank = AfterValidator(lambda value: _not_blank(value))


# stripped before the blank check, so a name of only spaces is a 422. any other spaces (a
# non-breaking one pasted from word, say) become normal single spaces, and the 200 character
# limit counts what's left. no control or invisible formatting characters either (zero-width
# spaces, right-to-left overrides), and at least one letter or digit, so a name can't look
# blank or pretend to be someone else's
def _persona_name(value: str) -> str:
    value = " ".join(_not_blank(value).split())
    if len(value) > 200:
        raise ValueError("can be at most 200 characters")
    if not value.isprintable():
        raise ValueError("can't contain control or invisible characters")
    if not any(char.isalnum() for char in value):
        raise ValueError("needs at least one letter or digit")
    return value


# the raw limit is looser (extra spaces get collapsed), it only stops huge bodies
PersonaName = Annotated[str, Field(max_length=1000), AfterValidator(_persona_name)]
OptionalText = Annotated[str, Field(max_length=2000), NoNul] | None
Profile = Annotated[str, Field(max_length=50000), NoNul]
Id = Annotated[int, Field(ge=1, le=2**63 - 1)]


# body for endpoint: POST /api/personas. you become its owner and it starts as a draft
class PersonaCreate(BaseModel):
    name: PersonaName
    kind: Literal["individual", "team"] = "individual"
    description: OptionalText = None
    visibility: Literal["private", "public"] = "private"
    # the employees it's built from (they review its drafts) and the documents it answers from
    contributor_ids: list[Id] = Field(default_factory=list, max_length=50)
    source_ids: list[Id] = Field(default_factory=list, max_length=500)
    profile: Profile = ""  # the first draft's text


# body for endpoint: PATCH /api/personas/{id}. only the fields you send change, and a list
# you send replaces the whole list (except sources you can't read, those stay on it)
class PersonaUpdate(BaseModel):
    name: PersonaName | None = None
    kind: Literal["individual", "team"] | None = None
    description: OptionalText = None
    visibility: Literal["private", "public"] | None = None
    contributor_ids: list[Id] | None = Field(default=None, max_length=50)
    source_ids: list[Id] | None = Field(default=None, max_length=500)
    # the persona's updated_at when you loaded it. if it changed since, the edit is a 409
    # instead of quietly undoing another one. leave it out to skip the check. it needs a
    # timezone, and milliseconds are enough (a javascript Date round trip is fine)
    updated_at: AwareDatetime | None = None


# body for endpoint: PUT /api/personas/{id}/draft
class DraftUpdate(BaseModel):
    profile: Profile
    # the updated_at of the newest version in GET /revisions when you loaded it (the open
    # draft, or the last approved or rejected one). a 409 if someone saved since
    updated_at: AwareDatetime | None = None


# body for endpoint: POST /api/personas/{id}/draft/submit (optional), the same check as above
class DraftSubmit(BaseModel):
    updated_at: AwareDatetime | None = None


# body for endpoint: POST /api/personas/{id}/draft/approve. the number and updated_at of the
# version you read in GET /revisions, so a click from a stale page can't sign off text you
# never saw (a 409)
class ApproveRequest(BaseModel):
    number: Id
    updated_at: AwareDatetime
    note: OptionalText = None


# body for endpoint: POST /api/personas/{id}/draft/reject, the same version check. say why,
# so the next draft can fix it
class RejectRequest(BaseModel):
    number: Id
    updated_at: AwareDatetime
    note: Annotated[str, Field(max_length=2000), NotBlank]


# who can consult a persona. private: only its owner, contributors and admins. named: those
# plus the colleagues in user_ids. everyone: every signed-in colleague
Availability = Literal["private", "named", "everyone"]


# body for endpoints: POST /api/personas/{id}/make-available and PUT /api/personas/{id}/sharing
class SharingUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    availability: Availability
    # the colleagues it's shared with, only for "named" (and at least one then)
    user_ids: list[uuid.UUID] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def named_needs_people(self) -> "SharingUpdate":
        if self.availability == "named" and not self.user_ids:
            raise ValueError("pick at least one colleague to share with")
        if self.availability != "named" and self.user_ids:
            raise ValueError("colleagues can only be picked for named sharing")
        return self


# a colleague, as the sharing picker shows them
class UserBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    name: str | None
    email: str


# response for GET /api/personas/{id}/suggested-questions: starter questions for a new chat,
# written from the persona's own material. empty when there are none to offer
class SuggestedQuestions(BaseModel):
    questions: list[str]


# response for endpoints: GET/PUT /api/personas/{id}/sharing
class SharingRead(BaseModel):
    availability: Availability
    published: bool
    users: list[UserBrief]


# response for the draft and review endpoints: one version of a persona's profile
class PersonaRevisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int
    status: Literal["draft", "in_review", "approved", "rejected"]
    # the documents it was built from: it's only shown to people who can open all of them
    source_document_ids: list[int]
    profile: str
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None
    reviewed_at: datetime | None
    review_note: str | None


# ----analytics----
# response body for endpoint: /api/analytics/chat/summary


# one bar in "Conversations by persona"
class PersonaUsage(BaseModel):
    employee_id: int
    name: str
    conversations: int


# one row in "Common topics"
class TopicCount(BaseModel):
    questions: int
    topic: str
    conversations: int


class PersonaUserUsage(BaseModel):
    persona_id: int
    persona: str
    # one person or a team, for the icon by the name. None for all documents and for a persona
    # the viewer can't see (its name is hidden too)
    persona_kind: PersonaKind | None = None
    user_id: uuid.UUID
    user: str
    conversations: int
    messages: int
    # finished questions (stopped replies left out), the base of answered_rate
    requests: int
    answered: int
    answered_rate: float | None
    # replies that failed (status error), out of the same requests
    errors: int
    usage_ms: int
    last_used: datetime


class CaptureItem(BaseModel):
    kind: Literal["document", "interview"]
    id: str
    title: str
    user_id: uuid.UUID | None
    user: str
    employee_id: int | None
    employee: str | None
    status: str
    confirmed_at: datetime | None = None
    turns: int | None = None
    created_at: datetime


class CapturePage(BaseModel):
    items: list[CaptureItem]
    next_cursor: str | None
    scope: Literal["all", "own"]


# who a common question was asked of. persona_id is null for chats with no persona picked
class QuestionPersona(BaseModel):
    persona_id: int | None
    persona: str
    # one person or a team, for the icon by the name. None for all documents and for a persona
    # the viewer can't see (its name is hidden too)
    persona_kind: PersonaKind | None = None
    asks: int


# one row in "Common questions": questions with the same wording once case, punctuation and
# spacing are ignored. question is the latest wording someone used
class CommonQuestion(BaseModel):
    question: str
    asks: int
    conversations: int
    personas: list[QuestionPersona]
    last_asked: datetime


# one row in the interview topics list
class InterviewTopicCount(BaseModel):
    topic: str
    interviews: int
    answers: int


# "Interview answer patterns", from the interview turns answered in the range
class InterviewPatterns(BaseModel):
    interviews: int
    answers: int
    # mean words per answer, null when there are no answers
    avg_answer_words: float | None
    # (interview, topic) pairs answered in interviews the agent ran, and how many took a
    # follow-up (more than one answer)
    topics_covered: int
    topics_followed_up: int
    follow_up_rate: float | None
    topics: list[InterviewTopicCount]


# how every finished reply in the range ended (ChatStorage/status.py). requests = answered +
# no_answer + error; cancelled replies (the asker left) are counted here but not as requests
class AnswerOutcomes(BaseModel):
    answered: int
    no_answer: int
    error: int
    cancelled: int


# the same headline numbers for the equally long period just before the range, so each tile
# can show its change
class PeriodTotals(BaseModel):
    from_: date = Field(serialization_alias="from")
    to: date
    conversations: int
    requests: int
    answered: int
    answered_rate: float | None
    usage_ms: int
    used_personas: int
    active_users: int


# one day of the activity chart (UTC days, every day in the range, zeros included)
class DailyActivity(BaseModel):
    day: date
    conversations: int
    questions: int
    answered: int
    # questions whose reply was a no-answer or an error
    unanswered: int


# a question no persona could answer: its reply was a no-answer. grouped like common
# questions; persona is the one it was asked of
class UnansweredQuestion(BaseModel):
    question: str
    asks: int
    persona_id: int | None
    persona: str
    # one person or a team, for the icon by the name. None for all documents and for a persona
    # the viewer can't see (its name is hidden too)
    persona_kind: PersonaKind | None = None
    last_asked: datetime


# something the AI interviewer said is still missing from a topic (interviews.summary gaps)
class InterviewGap(BaseModel):
    interview_id: uuid.UUID
    subject: str
    topic: str
    gap: str


# "Knowledge Gaps": what people asked and didn't get answered, plus what interviews flagged as
# missing, so the next interview knows what to ask
class KnowledgeGaps(BaseModel):
    unanswered_total: int
    unanswered: list[UnansweredQuestion]
    interview_gaps_total: int
    interview_gaps: list[InterviewGap]


# a document cited in answers in the range. answers counts replies citing it at least once
class CitedDocument(BaseModel):
    document_id: int
    title: str
    answers: int
    last_cited: datetime


# a source of a published persona that no answer cited in the range
class UncitedDocument(BaseModel):
    document_id: int
    title: str
    persona_id: int
    persona: str
    # one person or a team, for the icon by the name. None for all documents and for a persona
    # the viewer can't see (its name is hidden too)
    persona_kind: PersonaKind | None = None


# "Document Citations": only documents the viewer can open are named. sources counts the
# published personas' source documents in scope, cited how many of them were cited
class DocumentCitations(BaseModel):
    answers_with_citations: int
    cited: list[CitedDocument]
    sources: int
    sources_cited: int
    never_cited: list[UncitedDocument]


# "Pilot Success Measures", each measured from stored data. None when there's nothing to
# measure yet
class PilotMeasures(BaseModel):
    # interviews finished in the range, and their mean active time (Interview.elapsed_ms)
    interviews_measured: int
    avg_interview_minutes: float | None
    # interviews confirmed in the range that a persona version was written after, and the
    # median hours from confirming the interview to the first such version
    drafts_measured: int
    median_hours_to_draft: float | None
    # interview topics summarized in the range, and how many the interviewer marked with no gaps
    topics_summarized: int
    topics_fully_captured: int
    # published personas in scope, and how many of them answered at least one question
    published_personas: int
    working_personas: int


# one week of the adoption chart (weeks start on Monday, UTC)
class WeeklyUsers(BaseModel):
    week_start: date
    users: int


# "Adoption": admins only, None for everyone else. returning users also chatted in the
# previous period; new users chatted for the first time in the range
class Adoption(BaseModel):
    active_users: int
    returning_users: int
    new_users: int
    weekly: list[WeeklyUsers]


# "Persona Review Pipeline": each persona counted once, by its latest version. admins see
# every persona, everyone else the ones they own or contribute to
class ReviewFunnel(BaseModel):
    draft: int
    in_review: int
    approved: int
    rejected: int
    published: int
    # mean hours from submitting a version for review to its decision, over versions decided
    # in the range
    avg_review_hours: float | None
    reviews_measured: int


# how long answered replies took, from the question to the end of the reply (duration_ms).
# no-answer replies skip the model, so they'd make it look faster than it is and are left out
class ResponseTimes(BaseModel):
    replies_measured: int
    median_ms: int | None
    p95_ms: int | None


# "Conversation Depth": chats with at least one question in the range. single_turn chats had
# exactly one question there, multi_turn two or more (questions before the range don't count).
# short / medium / long split the same chats by their replies' summed usage_ms in the range:
# under 60000 ms, 60000 to 600000 ms (both ends included), over 600000 ms
class ConversationDepth(BaseModel):
    conversations: int
    single_turn: int
    multi_turn: int
    # questions per chat, rounded to 2 places, None with no chats
    avg_questions: float | None
    short: int
    medium: int
    long: int


# answers from personas built with someone who has since left the company (users.left_at),
# the knowledge the platform kept. people names up to three of them
class RetainedKnowledge(BaseModel):
    answers: int
    personas: int
    people: list[str]


class ChatAnalytics(BaseModel):
    # "from" is a python keyword, so the field is from_ and only the json says "from"
    from_: date = Field(serialization_alias="from")
    to: date
    # "all" for admins, "own" for everyone else
    scope: Literal["all", "own"]
    conversations: int
    # finished questions (stopped replies left out), the base of answered_rate
    requests: int
    answered: int
    answered_rate: float | None
    # total time spent in chat over the range, see ChatStorage/conversations.py think_ms
    usage_ms: int
    used_personas: int
    persona_users: list[PersonaUserUsage]
    personas: list[PersonaUsage]
    topics: list[TopicCount]
    questions: list[CommonQuestion]
    interviews: InterviewPatterns
    # people who sent at least one question in the range (just the viewer for "own")
    active_users: int
    outcomes: AnswerOutcomes
    previous: PeriodTotals
    daily: list[DailyActivity]
    gaps: KnowledgeGaps
    citations: DocumentCitations
    pilot: PilotMeasures
    adoption: Adoption | None
    review: ReviewFunnel
    response_times: ResponseTimes
    retained: RetainedKnowledge
    depth: ConversationDepth


# ----chat history----
# request and response bodies for endpoints: /api/chats


# one item in the chat sidebar
class ChatSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID | None = None
    title: str
    model: str | None
    # the persona the chat is with, fixed for the whole chat. None = all documents
    persona_id: int | None
    message_count: int
    # total time spent in this chat
    usage_ms: int
    created_at: datetime
    updated_at: datetime


# response for endpoint: GET /api/chats, pass next_cursor back as ?before= for the next page
class ChatList(BaseModel):
    items: list[ChatSummary]
    next_cursor: str | None


# response for GET /api/chats/personas: who your saved chats are with, for the Recents filter.
# persona_id, name and kind are None for chats with all documents; name and kind alone are None
# for a persona you can't see any more. kind (one person or a team) picks the sidebar's icon
class ChatPersona(BaseModel):
    persona_id: int | None
    name: str | None
    kind: PersonaKind | None
    chats: int


# a source shown under a saved reply, the same fields as the chat "metadata" event
class SavedSource(BaseModel):
    rank: int | None = None
    score: float | None = None
    document_id: int
    document_ids: list[int] | None = None  # every document behind it, several for a summary
    filename: str | None = None
    section: str | None = None
    excerpt: str | None = None  # the start of its text, for the citation preview


class SavedMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    status: Literal["complete", "no_answer", "error", "cancelled"]
    message_id: uuid.UUID | None
    model: str | None
    document_ids: list[int]
    sources: list[SavedSource]
    # assistant rows: how long the reply took, and the time this turn counted as usage
    duration_ms: int | None
    usage_ms: int | None
    created_at: datetime


# response for endpoint: GET /api/chats/{id}
class ChatDetail(ChatSummary):
    messages: list[SavedMessage]


class ProjectName(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str


class ProjectAssignment(BaseModel):
    project_id: uuid.UUID | None


# body for endpoint: PATCH /api/chats/{id}
class ChatRename(BaseModel):
    title: str = Field(min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title can't be blank")
        return value


# ----interviews----
# request and response bodies for endpoints: /api/interviews

TEXT_LIMIT = 20_000


def _no_nul(value: str) -> str:
    # postgres text can't hold \x00, so without this it would be a 500 on save
    if "\x00" in value:
        raise ValueError("can't contain null characters")
    return value


def _not_blank(value: str) -> str:
    value = _no_nul(value).strip()
    if not value:
        raise ValueError("can't be blank")
    return value


# body for endpoint: POST /api/interviews
def _one_line(value: str | None) -> str | None:
    # "  jane   doe " → "jane doe", so spacing can't make a second jane doe
    if value is None:
        return None
    return " ".join(_not_blank(value).split())


class InterviewProfile(BaseModel):
    """Who the interview is about: the name, job title, discipline and office on your
    employee profile.

    Before you have a profile, full_name is your signup name and the rest are None, which
    the setup form takes as "ask for it"."""

    full_name: str
    title: str | None
    discipline: str | None
    office: str | None


class InterviewProfileUpdate(BaseModel):
    """Saves these on your profile. A field left out keeps its value."""

    full_name: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=200)
    discipline: str | None = Field(default=None, max_length=200)
    office: str | None = Field(default=None, max_length=200)

    @field_validator("full_name", "title", "discipline", "office")
    @classmethod
    def clean(cls, value: str | None) -> str | None:
        return _one_line(value)


class InterviewStart(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    # free text label. the link to the person is employee_id, set from the caller's profile
    target_persona: str = Field(min_length=1, max_length=200)
    # the interviewee's job role
    role: str | None = Field(default=None, max_length=200)
    # the topics to cover, in order. progress is an index into this list
    topics: list[str] = Field(min_length=1, max_length=5)
    # which persona the confirmed transcript goes into: the interviewee's own, or the shared
    # one for their role (which needs a role)
    persona_target: InterviewPersonaTarget = InterviewPersonaTarget.INDIVIDUAL
    # the name your employee profile goes by. the setup form fills in your signup name and
    # you can change it. left out, the profile keeps the name it has
    full_name: str | None = Field(default=None, max_length=200)

    @field_validator("subject", "target_persona")
    @classmethod
    def required_text(cls, value: str) -> str:
        return _not_blank(value)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return _one_line(value)

    @field_validator("role")
    @classmethod
    def optional_text(cls, value: str | None) -> str | None:
        value = _no_nul(value).strip() if value else None
        return value or None

    @field_validator("topics")
    @classmethod
    def clean_topics(cls, topics: list[str]) -> list[str]:
        cleaned = [_not_blank(topic) for topic in topics]
        if any(len(topic) > 200 for topic in cleaned):
            raise ValueError("a topic can be at most 200 characters")
        return cleaned

    @model_validator(mode="after")
    def role_persona_needs_role(self) -> "InterviewStart":
        if self.persona_target == InterviewPersonaTarget.ROLE and not self.role:
            raise ValueError("pick a role to build the role persona")
        return self


# body for endpoint: POST /api/interviews/{id}/turns
class InterviewTurn(BaseModel):
    question: str = Field(min_length=1, max_length=TEXT_LIMIT)
    answer: str = Field(min_length=1, max_length=TEXT_LIMIT)
    # move progress to this topic. left out, progress stays where it is
    current_topic: int | None = Field(default=None, ge=0)
    # when the question was asked, the answer is timed when it's saved. a time in the
    # future (client clock ahead) is saved as the answer time
    asked_at: AwareDatetime | None = None

    @field_validator("question", "answer")
    @classmethod
    def required_text(cls, value: str) -> str:
        return _not_blank(value)


# body for endpoint: POST /api/interviews/{id}/answer. turn is how many turns the interview
# had when next_question was shown, so a resent answer can't be saved to the question after it
class InterviewQuestionVersion(BaseModel):
    turn: int = Field(ge=0)
    question: str


class InterviewAnswer(BaseModel):
    question: str | None = None
    turn: int = Field(ge=0)
    answer: str = Field(min_length=1, max_length=TEXT_LIMIT)

    @field_validator("answer")
    @classmethod
    def required_text(cls, value: str) -> str:
        return _not_blank(value)


class ReviewedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    answer: str = Field(min_length=1, max_length=TEXT_LIMIT)

    @field_validator("answer")
    @classmethod
    def required_text(cls, value: str) -> str:
        return _not_blank(value)


class TranscriptConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[ReviewedAnswer] = Field(min_length=1)


# one saved question/answer
class InterviewTurnRead(BaseModel):
    id: int
    model_config = ConfigDict(from_attributes=True)

    question: str
    answer: str
    # index into the interview's topics. null for turns saved before turns had topics
    topic: int | None
    # null when the client didn't send it
    asked_at: datetime | None
    answered_at: datetime


# one item in the interview list, everything but the turns
class InterviewSummary(BaseModel):
    clock_ms: int

    model_config = ConfigDict(from_attributes=True)

    interview_id: uuid.UUID
    # who ran the interview, so an admin listing everyone's can tell them apart
    user_id: uuid.UUID
    # the employee profile it captures knowledge from, the same id documents point at
    employee_id: int | None
    subject: str | None
    target_persona: str | None
    role: str | None
    status: InterviewStatus
    topics: list[str]
    current_topic: int
    created_at: datetime
    updated_at: datetime
    # null while the interview is still going
    ended_at: datetime | None
    confirmed_at: datetime | None
    document_id: int | None
    persona_target: InterviewPersonaTarget
    # the persona the confirmed transcript went into, and how that went: building, drafted,
    # deferred (a version was in review, it runs again once that's decided) or failed
    persona_id: int | None
    persona_status: Literal["building", "drafted", "deferred", "failed"] | None
    persona_error: str | None


# response for endpoint: GET /api/interviews
class InterviewList(BaseModel):
    items: list[InterviewSummary]


# what an interview captured on one topic, and what is still missing
class CapturedTopic(BaseModel):
    topic: str
    captured: list[str]
    gaps: list[str]


# response for endpoints: GET /api/interviews/{id}, and every write
class InterviewDetail(InterviewSummary):
    # Server time avoids relying on the browser's wall clock. Together these
    # fields describe the countable interval since the last saved answer.
    server_time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    answer_interval_limit_ms: int = Field(
        default_factory=lambda: get_settings().chat_idle_minutes * 60000
    )
    answer_mode: Literal["unstarted", "manual", "agent"] = "unstarted"
    # oldest first, [] before the first turn
    turns: list[InterviewTurnRead]
    # the agent's question to answer next, null once the interview is completed
    next_question: str | None
    # set by the agent when the interview is completed
    summary: list[CapturedTopic] | None


# ----health----
# response bodies for endpoints: /api/health


# response for endpoint: /api/health
# not wired to the route yet, it still returns a plain dict
class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    environment: str


# ----embedding map----
# response for endpoint: /api/embeddings/3d. the raw vectors never leave the backend


# one chunk on the map
class EmbeddingPoint(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    x: float
    y: float
    z: float
    # whose knowledge it is: the employee who owns the document, or a persona built from it
    category: str
    text_preview: str


class EmbeddingMap(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    points: list[EmbeddingPoint]
    # true when more chunks exist than embedding_map_max_points, only the first ones are shown
    truncated: bool
    # what category means: "employee" or "persona"
    group_by: Literal["employee", "persona"] = "employee"
