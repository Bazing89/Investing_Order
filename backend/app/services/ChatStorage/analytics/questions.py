"""The "Common questions" panel: the questions people ask most often, read from saved chats.

Questions count together when their wording matches once case, punctuation and spacing are
ignored, so "Why piles?" and "why  piles" are one question. No model call is involved.

Only questions people typed count. Clicking one of a persona's suggested starter questions
sends its exact text, so a message that matches one of its persona's current starters is left
out: otherwise the suggestions would top the list just for being on screen."""

from sqlalchemy import ColumnElement, any_, distinct, exists, func, select
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChatConversation, ChatMessageRow, Persona, User
from app.schemas import CommonQuestion, QuestionPersona
from app.services.persona_access import visible_kind, visible_name

Message, Chat = ChatMessageRow, ChatConversation
# how many questions the panel shows
TOP = 5
# shorter messages ("hi", "thanks", "ok then") are chat, not questions worth ranking
MIN_WORDS = 3


def normalized(text):
    """Lowercase, punctuation turned into spaces and runs of whitespace made one space, so
    "cross-office" and "cross office" match. Apostrophes are dropped instead ("we're" -> "were")
    so contractions stay one word."""
    no_apostrophes = func.regexp_replace(func.lower(text), "['’]", "", "g")
    letters = func.regexp_replace(no_apostrophes, r"[^[:alnum:][:space:]]+", " ", "g")
    return func.btrim(func.regexp_replace(letters, r"\s+", " ", "g"))


async def common(db: AsyncSession, user: User, in_range: ColumnElement[bool]):
    """The most asked questions. in_range is metrics.summary's date and owner filter."""
    # a click on one of the chat's persona's starter questions (sent verbatim)
    starter = exists().where(
        Persona.id == Chat.persona_id,
        func.btrim(Message.content) == any_(Persona.suggested_questions),
    )
    asked = (
        select(
            normalized(Message.content).label("key"),
            Message.id,
            Message.content,
            Message.created_at,
            Message.conversation_id,
            Chat.persona_id,
        )
        .select_from(Message)
        .join(Chat, Chat.id == Message.conversation_id)
        .where(in_range, Message.role == "user", ~starter)
        .subquery()
    )
    words = func.cardinality(func.regexp_split_to_array(asked.c.key, " "))
    asks = func.count().label("asks")
    last = func.max(asked.c.created_at)
    # the wording the most recent asker used stands in for the whole group (id breaks ties
    # between rows saved in the same transaction)
    newest_first = (asked.c.created_at.desc(), asked.c.id.desc())
    latest = func.array_agg(aggregate_order_by(asked.c.content, *newest_first))[1]
    top = (
        await db.execute(
            select(asked.c.key, latest, asks, func.count(distinct(asked.c.conversation_id)), last)
            .where(words >= MIN_WORDS)
            .group_by(asked.c.key)
            .order_by(asks.desc(), last.desc(), asked.c.key)
            .limit(TOP)
        )
    ).all()
    if not top:
        return []

    # who each of those questions was asked of. names follow the same visibility rule as the
    # persona usage panel, so a persona the viewer can't open isn't named
    name = visible_name(user, asked.c.persona_id)
    per_persona = func.count().label("asks")
    rows = (
        await db.execute(
            select(asked.c.key, asked.c.persona_id, name, visible_kind(user), per_persona)
            .select_from(asked)
            .outerjoin(Persona, Persona.id == asked.c.persona_id)
            .where(asked.c.key.in_([row[0] for row in top]))
            .group_by(asked.c.key, asked.c.persona_id, Persona.id)
            .order_by(per_persona.desc(), name)
        )
    ).all()
    personas: dict[str, list[QuestionPersona]] = {}
    for key, persona_id, persona, kind, n in rows:
        personas.setdefault(key, []).append(
            QuestionPersona(persona_id=persona_id, persona=persona, persona_kind=kind, asks=n)
        )
    return [
        CommonQuestion(
            question=question,
            asks=n,
            conversations=chats,
            personas=personas.get(key, []),
            last_asked=last_asked,
        )
        for key, question, n, chats, last_asked in top
    ]
