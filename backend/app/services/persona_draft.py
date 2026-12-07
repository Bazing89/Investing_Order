"""Builds a persona's draft profile from its approved knowledge (S4-13): the confirmed
interviews of the people it's built from, and the persona's indexed sources.

The model sees numbered evidence: A1, A2... are interview answers, D1, D2... are passages from
documents, S1, S2... are RAPTOR summaries of sources too long to fit (raptor.py). Interviewer
questions are shown next to their answers but get no number, so they can never be cited. Every
point the model writes cites evidence, and who it's credited to comes from those ids, not from
the model: a point that cites nothing real is dropped.

Documents are only used when everyone who may see the persona can open them
(persona_access.readable_by_its_audience). Interviews are used whatever the persona's
visibility: confirming an interview is consent to its answers being used in the personas built
from that person, for anyone who can see them. Deleting the interview withdraws it. Deleting
only its transcript document doesn't, since the answers are the interview's own and confirming
again rebuilds the transcript from them.

Building a draft is two steps: gather() reads everything from the database, write() calls the
model. The route gives its connection back in between, so a slow model never holds one.
"""

import re
import uuid
from collections import Counter, defaultdict, deque
from dataclasses import dataclass

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.config import Settings
from app.models import (
    Document,
    Employee,
    Interview,
    Persona,
    PersonaContributor,
    PersonaSummary,
    Section,
)
from app.models import PersonaSource as Source
from app.services import llm
from app.services.persona_access import readable_by_its_audience

PROMPT = """You are drafting the profile of a Langan knowledge persona: what colleagues read \
and chat with, built only from the evidence below.

The evidence is numbered: A1, A2... are interview answers, D1, D2... are passages from \
documents, S1, S2... are summaries of documents too long to include whole. Interviewer \
questions are shown only so you know what an answer replies to. They are not knowledge: never \
cite them, never state anything that only a question says, and never name a project, person or \
claim that only a question mentions, not even to say an answer didn't take it up.

Write:
- overview: two or three sentences on who this persona is and what it knows.
- topics: the knowledge by topic. Use these interview topics where they fit, and a short new \
topic name for anything else: {topics}
- decisions: decisions the evidence documents, and how and why they were made.
- style: how the contributors work and communicate.
- gaps: what a colleague would want to know that the evidence doesn't cover.
When the evidence comes from several contributors, the overview and the topics cover what each \
of them knows, not only the one with the most evidence.
Each point is one short sentence and cites the ids it comes from."""


# "[A1]", "(A1, D2)", "[S3; A4]": evidence ids written into the text
EVIDENCE_IDS = re.compile(r"\s*[\[(]\s*[ADS]\d+(?:\s*[,;]\s*[ADS]\d+)*\s*[\])]", re.IGNORECASE)


class Point(BaseModel):
    text: str
    evidence: list[str] = Field(description="Ids of the answers or passages, e.g. A3, D1")


class TopicPoints(BaseModel):
    topic: str
    points: list[Point]


class Draft(BaseModel):
    overview: str
    topics: list[TopicPoints]
    decisions: list[Point]
    style: list[Point]
    gaps: list[str]


@dataclass(frozen=True)
class Evidence:
    contributor: str
    source: str  # where it's from, as the draft cites it


class Material:
    """The numbered evidence the model reads, kept within the size budget."""

    def __init__(self, budget: int) -> None:
        self.budget = budget
        self.parts: list[str] = []
        self.evidence: dict[str, Evidence] = {}
        self.numbers: Counter[str] = Counter()
        self.sources: list[str] = []  # what made it in, for the draft's Sources section
        # what didn't fit, by ("document" or "interview", id): two files can share a name
        self.left_out: dict[tuple[str, int], str] = {}
        self.texts: dict[str, str] = {}  # what each id says, to check a point against it
        self.asked: set[str] = set()  # names the interviewer's questions use (question_names())
        # the documents whose passages or summaries made it in: the draft is built from these
        self.documents: set[int] = set()

    def add(self, prefix: str, text: str, evidence: Evidence, context: str = "") -> bool:
        key = f"{prefix}{self.numbers[prefix] + 1}"
        part = f"{context}{key}: {text}"
        if self.budget < len(part):
            return False
        self.budget -= len(part)
        self.numbers[prefix] += 1
        self.parts.append(part)
        self.evidence[key] = evidence
        self.texts[key] = text
        return True

    def add_source(self, label: str, added: list[bool], key: tuple[str, int]) -> None:
        if any(added):
            self.sources.append(label)
        if not all(added):
            self.left_out[key] = label


@dataclass
class Gathered:
    """Everything write() needs, read from the database by gather(): no database after this."""

    name: str
    material: Material
    topics: list[str]
    gaps: list[str]  # what's missing, known before the model writes (it adds its own)


async def gather(db: AsyncSession, persona: Persona, settings: Settings) -> Gathered:
    """Reads the persona's approved knowledge into numbered evidence. 409 if there's nothing
    approved to build from yet."""
    contributors = select(PersonaContributor.employee_id).where(
        PersonaContributor.persona_id == persona.id
    )
    people = select(Employee.id, Employee.full_name).where(Employee.id.in_(contributors))
    names = dict((await db.execute(people)).all())
    interviews = list(
        await db.scalars(
            select(Interview)
            .options(selectinload(Interview.turns))
            .where(Interview.employee_id.in_(contributors), Interview.confirmed_at.is_not(None))
            .order_by(Interview.confirmed_at, Interview.interview_id)
        )
    )
    # transcripts are read from the interviews themselves, where questions and answers are apart
    sources = (
        select(Document)
        .join(Source, Source.document_id == Document.id)
        .where(Source.persona_id == persona.id, Document.doc_type.is_distinct_from("interview"))
    )
    # only what everyone who may read the profile can open: a reviewer or a colleague never
    # sees a filename or passage from a document they can't open
    readable = list(
        await db.scalars(
            sources.options(joinedload(Document.employee))
            .where(await readable_by_its_audience(db, persona))
            .order_by(Document.id)
        )
    )
    hidden = await db.scalar(select(func.count()).select_from(sources.subquery())) - len(readable)
    indexed = [d for d in readable if d.status == "indexed"]
    sections = defaultdict(list)
    for document_id, heading, content in await db.execute(
        select(Section.document_id, Section.heading, Section.content)
        .where(Section.document_id.in_([d.id for d in indexed]))
        .order_by(Section.document_id, Section.ordinal)
    ):
        sections[document_id].append(f"({heading}) {content}")

    material = Material(settings.max_context_chars)
    topics: list[str] = []
    for interview in interviews:  # the interview topics, in the order they were asked
        for turn in interview.turns:
            if turn.topic is not None and interview.topics[turn.topic] not in topics:
                topics.append(interview.topics[turn.topic])

    # the persona's contributors take turns, one answer or section each, so a persona built from
    # several people never spends the whole budget on one of them (whoever was interviewed at
    # length, or uploaded first). each person's own material keeps its order, interview answers
    # before document sections. sources from anyone who isn't a contributor are read after
    # them, in upload order, so a persona built from one person (or nobody) reads as before
    queues: dict[int, deque] = defaultdict(deque)
    others: deque = deque()
    for interview in interviews:
        for turn in interview.turns:
            queues[interview.employee_id].append((interview, turn))
    for document in indexed:
        for text in sections[document.id]:
            line = queues[document.employee_id] if document.employee_id in names else others
            line.append((document, text))
    answered: dict[uuid.UUID, list[bool]] = defaultdict(list)  # by interview id
    used: dict[int, list[bool]] = defaultdict(list)  # by document id

    def take(item: Interview | Document, part) -> None:
        if isinstance(item, Interview):
            topic = item.topics[part.topic] if part.topic is not None else "Interview"
            source = Evidence(names[item.employee_id], f'interview "{item.subject or "Interview"}"')
            context = f"[{topic}] Interviewer (context only): {part.question}\n"
            added = material.add("A", part.answer, source, context)
            answered[item.interview_id].append(added)
            if added:  # only questions the model saw can lend it names
                material.asked |= question_names(part.question)
        else:
            source = Evidence(item.employee.full_name, item.filename)
            used[item.id].append(material.add("D", part, source, f"{item.filename} "))

    while queues:
        for person in list(queues):
            take(*queues[person].popleft())
            if not queues[person]:
                del queues[person]
    for item, part in others:
        take(item, part)

    for interview in interviews:
        name, subject = names[interview.employee_id], interview.subject or "Interview"
        label = f'Interview "{subject}" with {name}, confirmed {interview.confirmed_at:%Y-%m-%d}'
        material.add_source(
            label, answered[interview.interview_id], ("interview", interview.interview_id)
        )
    for document in indexed:
        label = f"{document.filename} ({document.employee.full_name})"
        material.add_source(label, used[document.id], ("document", document.id))
        if any(used[document.id]):
            material.documents.add(document.id)
    summarized = await add_summaries(db, persona, indexed, material)
    if not material.evidence:
        raise HTTPException(
            409, "Nothing approved to build from yet: confirm an interview or add indexed sources"
        )

    gaps = []
    interviewed = {i.employee_id for i in interviews}
    gaps += [
        f"No confirmed interview from {n} yet" for i, n in names.items() if i not in interviewed
    ]
    for interview in interviews:  # what the interview agent noted was missing
        for topic in interview.summary or []:
            gaps += [
                f"{topic['topic']}: {g} ({names[interview.employee_id]})" for g in topic["gaps"]
            ]
    if waiting := [d.filename for d in readable if d.status != "indexed"]:
        gaps.append(f"Not indexed yet, so not used: {', '.join(waiting)}")
    if hidden:
        gaps.append(f"{hidden} source(s) left out: not everyone who sees the persona can open them")
    # a summary is never all of a document: one that didn't fit is only partly in, at best
    partly = [label for key, label in material.left_out.items() if key in summarized]
    if partly:
        gaps.append(f"Only partly in this draft (the rest through summaries): {', '.join(partly)}")
    if missing := [label for key, label in material.left_out.items() if key not in summarized]:
        gaps.append(f"Too long to fit in one draft: {', '.join(missing)}")
    return Gathered(persona.name, material, topics, gaps)


async def write(gathered: Gathered, settings: Settings) -> tuple[str, list[int]]:
    """The draft profile, as Markdown, and the ids of the documents it was built from. 502 if
    the model fails. Uses no database, so the caller can give its connection back first."""
    material = gathered.material
    try:
        draft = await (
            llm.chat_model(settings)
            .with_structured_output(Draft)
            .ainvoke(
                [
                    ("system", PROMPT.format(topics=", ".join(gathered.topics) or "(none)")),
                    ("human", "\n\n".join(material.parts)),
                ]
            )
        )
    except Exception as error:
        raise HTTPException(502, "The model couldn't write the draft, please try again") from error
    # a copy: render adds to the gaps, and the same gathered evidence can be written again
    profile = render(gathered.name, draft, material, gathered.topics, list(gathered.gaps))
    return profile, sorted(material.documents)


async def add_summaries(
    db: AsyncSession, persona: Persona, indexed: list[Document], material: Material
) -> set[tuple[str, int]]:
    """For sources too long to fit: the persona's RAPTOR summaries of them, broadest first and
    one per document (raptor.py). Only summaries built entirely from the indexed sources here,
    which everyone who sees the persona can read. Matched by document id, never by filename.

    Returns:
        The left-out documents that got a summary: still only partly in the draft.
    """
    left_out = {i for kind, i in material.left_out if kind == "document"}
    if not left_out:
        return set()
    by_id = {d.id: d for d in indexed}
    summaries = await db.scalars(
        select(PersonaSummary)
        .where(
            PersonaSummary.persona_id == persona.id,
            PersonaSummary.document_ids.contained_by(list(by_id)),
        )
        .order_by(PersonaSummary.level.desc(), PersonaSummary.id)
    )
    summarized: set[int] = set()
    for summary in summaries:
        if not set(summary.document_ids) & left_out - summarized:
            continue  # its documents are all in, or already have a summary
        files = [by_id[d].filename for d in summary.document_ids]
        people = ", ".join(sorted({by_id[d].employee.full_name for d in summary.document_ids}))
        if material.add("S", summary.content, Evidence(people, f"summary of {', '.join(files)}")):
            summarized |= set(summary.document_ids) & left_out
            material.sources.append(f"Summary of {', '.join(files)} ({people})")
            material.documents |= set(summary.document_ids)
    return {("document", i) for i in summarized}


def cited(point: Point, material: Material) -> list[Evidence]:
    """The evidence a point cites. Ids that aren't evidence (a question, a made up one) count
    for nothing, so a point that only has those is dropped. So is one that names something only
    a question said: its evidence doesn't back it."""
    if not plain(point.text):
        return []
    keys = dict.fromkeys(k.strip().upper() for k in point.evidence)
    keys = [k for k in keys if k in material.evidence]
    if borrowed(point.text, [material.texts[k] for k in keys], material):
        return []
    return [material.evidence[k] for k in keys]


def words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


def question_names(question: str) -> set[str]:
    """The words a question capitalizes mid-sentence, as written: names like "Kestrel Bridge".
    The first word of each sentence is skipped, it's capitalized anyway ("What", "Our")."""
    found: set[str] = set()
    for sentence in re.split(r"[.?!:;]\s+", question):
        found |= {w for w in re.findall(r"\w+", sentence)[1:] if w[0].isupper()}
    return found - {"I"}


def borrowed(text: str, evidence: list[str], material: Material) -> bool:
    """Whether the text uses a name from an interviewer's question that its evidence never
    says, so it can only have come from the question."""
    named = set(re.findall(r"\w+", text)) & material.asked  # spelled as the question has it
    return bool({n.lower() for n in named} - words(" ".join(evidence)))


def overview(text: str, material: Material) -> str:
    """The overview cites nothing, so it's checked against all the evidence: a sentence that
    names something only a question said is left out."""
    everything = list(material.texts.values())
    sentences = re.split(r"(?<=[.!?])\s+", plain(text))
    return " ".join(s for s in sentences if not borrowed(s, everything, material))


def plain(text: str) -> str:
    """The text without evidence ids the model wrote into it, like "[A1, D2]": those are for
    checking citations, the draft shows where each point comes from itself."""
    return EVIDENCE_IDS.sub("", text).strip()


def where(evidence: list[Evidence]) -> str:
    return "; ".join(dict.fromkeys(e.source for e in evidence))


def render(name: str, draft: Draft, material: Material, topics: list[str], gaps: list[str]) -> str:
    lines = [f"# {name}", "", overview(draft.overview, material), "", "## Knowledge by topic"]
    # interview topics first, in interview order, then the ones the model named
    titles = {t.lower(): t for t in topics}
    by_topic: dict[str, list[Point]] = {key: [] for key in titles}
    for group in draft.topics:
        key = group.topic.strip().lower()
        titles.setdefault(key, group.topic.strip())
        by_topic.setdefault(key, []).extend(group.points)
    for key, points in by_topic.items():
        # grouped by who said it: one person, or several when a point cites more than one
        people: dict[str, list[str]] = defaultdict(list)
        for point in points:
            if evidence := cited(point, material):
                person = ", ".join(sorted({e.contributor for e in evidence}))
                people[person].append(f"- {plain(point.text)} ({where(evidence)})")
        if not people:
            gaps.append(f"No knowledge captured on {titles[key]} yet")
            continue
        lines += ["", f"### {titles[key]}"]
        for person in sorted(people):
            lines += ["", f"**{person}**", "", *people[person]]

    for heading, points in (
        ("Decisions and how they're made", draft.decisions),
        ("Style", draft.style),
    ):
        written = []
        for point in points:
            if evidence := cited(point, material):
                by = sorted({e.contributor for e in evidence})
                said = "; ".join(
                    f"{p}: {where([e for e in evidence if e.contributor == p])}" for p in by
                )
                written.append(f"- {plain(point.text)} ({said})")
        lines += ["", f"## {heading}", "", *(written or ["Nothing documented yet."])]

    gaps += [plain(g) for g in draft.gaps if plain(g)]
    lines += ["", "## Gaps", "", *([f"- {g}" for g in dict.fromkeys(gaps)] or ["None noted."])]
    lines += ["", "## Sources", "", *(f"- {s}" for s in material.sources)]
    return "\n".join(lines) + "\n"
