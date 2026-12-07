"""Create conversations, verify their owner, and calculate titles and reading time."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChatConversation
from app.services.ChatStorage.projects import own_project

TITLE_CHARS = 80


def title_for(question: str) -> str:
    title = " ".join(question.split())
    return title if len(title) <= TITLE_CHARS else title[: TITLE_CHARS - 1].rstrip() + "…"


async def claim(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    question: str,
    model: str,
    *,
    persona_id: int | None = None,
    project_id: uuid.UUID | None = None,
) -> ChatConversation | None:
    """The user's conversation, created on its first turn. None if it belongs to someone else.
    The persona and project are saved on the first turn. A chat keeps that persona:
    start_transcript refuses a turn that names another one."""
    try:
        if project_id is not None:
            existing = await db.get(ChatConversation, conversation_id)
            if existing is not None:
                return existing if existing.user_id == user_id else None
            await own_project(db, user_id, project_id)
        await db.execute(
            insert(ChatConversation)
            .values(
                id=conversation_id,
                user_id=user_id,
                title=title_for(question),
                model=model,
                persona_id=persona_id,
                project_id=project_id,
            )
            .on_conflict_do_nothing(index_elements=[ChatConversation.id])
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    chat = await db.get(ChatConversation, conversation_id)
    return chat if chat is not None and chat.user_id == user_id else None


def think_ms(chat: ChatConversation, idle: timedelta) -> int:
    """Time since the last reply ended, i.e. reading it and typing the next question.
    A gap longer than `idle` is a break and counts as 0. The first question counts as 0
    because we can't see when the user started typing it."""
    if chat.message_count == 0:
        return 0
    gap = datetime.now(UTC) - chat.updated_at
    return 0 if gap > idle else max(0, round(gap.total_seconds() * 1000))
