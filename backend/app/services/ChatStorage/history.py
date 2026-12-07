"""Read side of chat history. Every query is scoped to the caller's own conversations:
not even admins can read someone else's chats."""

import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import and_, delete, exists, func, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChatConversation, ChatMessageRow, Document, Persona, User
from app.schemas import ChatDetail, ChatList, ChatPersona, ChatSummary
from app.services.document_access import visible_to
from app.services.persona_access import persona_visible_to


def cursor_for(chat: ChatConversation) -> str:
    # utc with a Z, no "+00:00": a raw "+" in a query string reads back as a space
    updated_at = chat.updated_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return f"{updated_at}|{chat.id}"


def parse_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    """Decode the timestamp and ID used together to break pagination ties."""
    try:
        updated_at, chat_id = cursor.split("|")
        return datetime.fromisoformat(updated_at), uuid.UUID(chat_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid cursor") from None


async def list_chats(
    db: AsyncSession,
    user: User,
    limit: int,
    before: str | None,
    project_id: uuid.UUID | None = None,
    q: str | None = None,
    persona: int | Literal["none"] | None = None,
) -> ChatList:
    query = (
        select(ChatConversation)
        # message_count > 0 hides a conversation whose first turn failed before it was saved
        .where(ChatConversation.user_id == user.user_id, ChatConversation.message_count > 0)
        .order_by(ChatConversation.updated_at.desc(), ChatConversation.id.desc())
        .limit(limit + 1)  # The extra row detects another page without a count query.
    )
    if project_id is not None:
        query = query.where(ChatConversation.project_id == project_id)
    if persona == "none":
        query = query.where(ChatConversation.persona_id.is_(None))  # chats with all documents
    elif persona is not None:
        query = query.where(ChatConversation.persona_id == persona)
    if q and q.strip():
        # Literal substring matching: '%' and '_' in user input are not wildcards.
        term = q.strip()
        message_match = exists().where(
            ChatMessageRow.conversation_id == ChatConversation.id,
            ChatMessageRow.content.icontains(term, autoescape=True),
        )
        query = query.where(
            or_(ChatConversation.title.icontains(term, autoescape=True), message_match)
        )
    if before:
        # keyset paging: a chat bumped to the top while you scroll can't shift the pages
        query = query.where(
            tuple_(ChatConversation.updated_at, ChatConversation.id) < parse_cursor(before)
        )
    chats = (await db.scalars(query)).all()
    page = chats[:limit]
    return ChatList(
        items=[ChatSummary.model_validate(chat) for chat in page],
        next_cursor=cursor_for(page[-1]) if len(chats) > limit else None,
    )


async def chat_personas(db: AsyncSession, user: User) -> list[ChatPersona]:
    """Who your saved chats are with: each persona (or all documents) once, with its name and how
    many chats, the most recently used first (ties by id, so the order never shuffles). A
    persona you can't see any more keeps its place but not its name (None), the same as
    GET /api/personas/{id} hiding it: a rename after you lost access never reaches you. It never
    lists anyone else's chats. kind (one person or a team) is hidden the same way."""
    last_used = func.max(ChatConversation.updated_at)
    rows = await db.execute(
        select(ChatConversation.persona_id, Persona.name, Persona.kind, func.count())
        .outerjoin(
            Persona,
            and_(Persona.id == ChatConversation.persona_id, persona_visible_to(user)),
        )
        .where(ChatConversation.user_id == user.user_id, ChatConversation.message_count > 0)
        .group_by(ChatConversation.persona_id, Persona.name, Persona.kind)
        .order_by(last_used.desc(), ChatConversation.persona_id.asc().nulls_last())
    )
    return [
        ChatPersona(persona_id=pid, name=name, kind=kind, chats=count)
        for pid, name, kind, count in rows
    ]


async def own_chat(db: AsyncSession, user: User, chat_id: uuid.UUID) -> ChatConversation:
    """The caller's conversation, or 404 (also for someone else's, so ids can't be probed)."""
    chat = await db.get(ChatConversation, chat_id)
    if chat is None or chat.user_id != user.user_id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return chat


def behind(source: dict) -> set[int]:
    """Every document a saved source comes from: several for a RAPTOR summary. Sources saved
    before document_ids was kept come from one document, their document_id."""
    if "document_ids" in source:
        return set(source["document_ids"])
    return {source["document_id"]} if "document_id" in source else set()


async def get_chat(db: AsyncSession, user: User, chat_id: uuid.UUID) -> ChatDetail:
    """Load a saved transcript and filter document references by current access."""
    chat = await own_chat(db, user, chat_id)
    rows = (
        await db.scalars(
            select(ChatMessageRow)
            .where(ChatMessageRow.conversation_id == chat_id)
            .order_by(ChatMessageRow.id)
        )
    ).all()
    # documents the user lost access to since the chat drop out of its sources;
    # the reply text stays, it was shown to them when they could read the file
    mentioned = {i for row in rows for i in row.document_ids}
    mentioned |= {i for row in rows for s in row.sources for i in behind(s)}
    visible = set()
    if mentioned:
        visible = set(
            await db.scalars(
                select(Document.id).where(Document.id.in_(mentioned), visible_to(user))
            )
        )
    messages = [
        {
            "role": row.role,
            "content": row.content,
            "status": row.status,
            "message_id": row.message_id,
            "model": row.model,
            "document_ids": [i for i in row.document_ids if i in visible],
            "sources": [s for s in row.sources if (ids := behind(s)) and ids <= visible],
            "duration_ms": row.duration_ms,
            "usage_ms": row.usage_ms,
            "created_at": row.created_at,
        }
        for row in rows
    ]
    summary = ChatSummary.model_validate(chat).model_dump()
    return ChatDetail.model_validate({**summary, "messages": messages})


async def delete_all(db: AsyncSession, user: User) -> None:
    """Delete all conversations owned by the caller in one transaction."""
    await db.execute(delete(ChatConversation).where(ChatConversation.user_id == user.user_id))
    await db.commit()
