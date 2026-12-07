"""The "Document Citations" panel: which documents answers drew on, and which sources of the
personas in scope no answer used.

A reply saves the sources it was given (chat_messages.sources), and the answer cites them
inline as [n], n being the source's rank. A document counts as cited by a reply when the reply
contains its [n]. Replies saved before inline citations have no [n] at all, so for those every
source counts. A summary source stands for several documents (document_ids); each of them counts.

Only documents the viewer can open are named or counted (document_access.visible_to)."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    ColumnElement,
    and_,
    case,
    cast,
    distinct,
    func,
    or_,
    select,
    true,
)
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChatConversation, ChatMessageRow, Document, Persona, PersonaSource, User
from app.schemas import CitedDocument, DocumentCitations, UncitedDocument
from app.services.ChatStorage.status import COMPLETE
from app.services.document_access import visible_to
from app.services.persona_access import persona_visible_to
from app.services.roles import is_admin

Message, Chat = ChatMessageRow, ChatConversation
# how many documents each list shows
TOP = 5


def cited_documents(scope: ColumnElement[bool], start: datetime, end: datetime):
    """(reply id, document id, saved at) for every document each answered reply cites."""
    source = func.jsonb_array_elements(Message.sources).table_valued("value").alias("source")
    ids = (
        func.jsonb_array_elements_text(
            # a summary source lists document_ids; anything else (missing, null, not a list,
            # empty) falls back to its single document_id, so one odd row can't fail the query
            case(
                (
                    and_(
                        func.jsonb_typeof(source.c.value.op("->")("document_ids")) == "array",
                        func.jsonb_array_length(source.c.value.op("->")("document_ids")) > 0,
                    ),
                    source.c.value.op("->")("document_ids"),
                ),
                else_=func.jsonb_build_array(source.c.value.op("->")("document_id")),
            )
        )
        .table_valued("value")
        .alias("doc")
    )
    rank = source.c.value.op("->>")("rank")
    marker = func.concat("[", rank, "]")
    # the reply cites no source inline (saved before inline citations): every source counts
    no_markers = Message.content.op("!~")(r"\[[0-9]+\]")
    cites_it = or_(no_markers, and_(rank.is_not(None), func.strpos(Message.content, marker) > 0))
    return (
        select(
            Message.id.label("reply"),
            cast(ids.c.value, BigInteger).label("document_id"),
            Message.created_at.label("at"),
        )
        .select_from(Message)
        .join(Chat, Chat.id == Message.conversation_id)
        .join(source, true())
        .join(ids, true())
        .where(
            Message.role == "assistant",
            Message.status == COMPLETE,
            Message.created_at >= start,
            Message.created_at < end,
            scope,
            func.jsonb_typeof(Message.sources) == "array",
            # up to 18 digits always fits a bigint, so a corrupt huge id can't fail the cast
            ids.c.value.op("~")("^[0-9]{1,18}$"),
            cites_it,
        )
        .subquery()
    )


async def citations(
    db: AsyncSession, user: User, scope: ColumnElement[bool], start: datetime, end: datetime
):
    cited = cited_documents(scope, start, end)
    readable = visible_to(user)

    answers = func.count(distinct(cited.c.reply)).label("answers")
    last = func.max(cited.c.at)
    top = (
        await db.execute(
            select(Document.id, Document.title, Document.filename, answers, last)
            .select_from(cited)
            .join(Document, Document.id == cited.c.document_id)
            .where(readable)
            .group_by(Document.id)
            .order_by(answers.desc(), last.desc(), Document.id)
            .limit(TOP)
        )
    ).all()
    answers_with_citations = (
        await db.execute(
            select(func.count(distinct(cited.c.reply)))
            .select_from(cited)
            .join(Document, Document.id == cited.c.document_id)
            .where(readable)
        )
    ).scalar_one()

    # the source documents of the published personas in scope: every published persona for an
    # admin, otherwise the published personas the viewer chatted with in the range
    used = (
        select(Chat.persona_id)
        .select_from(Message)
        .join(Chat, Chat.id == Message.conversation_id)
        .where(scope, Message.created_at >= start, Message.created_at < end)
    )
    in_scope = true() if is_admin(user) else Persona.id.in_(used)
    # persona_sources is what a persona answers from (retrieval filters on it), so it's the
    # list a "never cited" source has to come from
    sources = (
        select(
            Persona.id.label("persona_id"),
            Persona.name.label("persona"),
            # only personas the viewer can see get this far, so their kind is fine to show
            Persona.kind.label("persona_kind"),
            PersonaSource.document_id.label("document_id"),
        )
        .select_from(Persona)
        .join(PersonaSource, PersonaSource.persona_id == Persona.id)
        .where(Persona.published_at.is_not(None), in_scope, persona_visible_to(user))
        .subquery()
    )
    # a plain IN lets Postgres build the cited set once (a hashed subplan), where a correlated
    # EXISTS re-ran the whole citation query for every source
    was_cited = sources.c.document_id.in_(select(cited.c.document_id))
    total, total_cited = (
        await db.execute(
            select(
                func.count(distinct(sources.c.document_id)),
                func.count(distinct(sources.c.document_id)).filter(was_cited),
            )
            .select_from(sources)
            .join(Document, Document.id == sources.c.document_id)
            .where(readable)
        )
    ).one()
    never = (
        await db.execute(
            select(
                Document.id,
                Document.title,
                Document.filename,
                sources.c.persona_id,
                sources.c.persona,
                sources.c.persona_kind,
            )
            .select_from(sources)
            .join(Document, Document.id == sources.c.document_id)
            .where(readable, ~was_cited)
            .ext(distinct_on(Document.id))
            .order_by(Document.id, sources.c.persona_id)
            .limit(TOP)
        )
    ).all()
    return DocumentCitations(
        answers_with_citations=answers_with_citations,
        cited=[
            CitedDocument(document_id=doc, title=title or filename, answers=n, last_cited=at)
            for doc, title, filename, n, at in top
        ],
        sources=total,
        sources_cited=total_cited,
        never_cited=[
            UncitedDocument(
                document_id=doc,
                title=title or filename,
                persona_id=persona_id,
                persona=persona,
                persona_kind=kind,
            )
            for doc, title, filename, persona_id, persona, kind in never
        ],
    )
