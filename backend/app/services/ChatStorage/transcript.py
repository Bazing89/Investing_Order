"""Observe streamed replies and save each question/reply pair atomically.

Save errors are logged without sensitive details and never interrupt the reply.
Pending writes are shielded so client disconnects do not cancel persistence.
"""

import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import ChatConversation, ChatMessageRow
from app.services.ChatStorage.analytics.topics import classify
from app.services.ChatStorage.status import CANCELLED, COMPLETE, ERROR, NO_ANSWER
from app.services.sse_reader import SseReader

LOG = logging.getLogger(__name__)
# Keep saves alive after the client leaves until their task completes.
_pending: set[asyncio.Task] = set()


@dataclass
class ChatTranscript:
    sessions: async_sessionmaker[AsyncSession]
    user_id: uuid.UUID
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    question: str
    model: str
    think_ms: int = 0
    require_save: bool = False
    replaces: uuid.UUID | None = None
    started: float = field(default_factory=time.monotonic)
    attached_ids: list[int] = field(default_factory=list)
    used_ids: list[int] = field(default_factory=list)
    answer: str = ""
    sources: list[dict] = field(default_factory=list)
    status: str | None = None
    _reader: SseReader = field(default_factory=SseReader)
    _saved: bool = False
    _save_ok: bool = False

    def attached(self, document_ids: list[int]) -> None:
        # dict.fromkeys drops repeats and keeps the order
        self.attached_ids = self.used_ids = list(dict.fromkeys(document_ids))

    def searched(self, document_ids: list[int]) -> None:
        self.used_ids = list(dict.fromkeys(document_ids))

    def observe(self, chunk: str | bytes) -> None:
        for event in self._reader.feed(chunk):
            kind = event.get("type")
            if kind == "token":
                self.answer += event.get("content") or ""
            elif kind == "metadata":
                self.sources = event.get("sources") or []
            elif kind == "done":
                self.finish(COMPLETE)
            elif kind == "error":
                # the provider's message is not kept: it can carry details we shouldn't store
                self.finish(ERROR)

    def finish(self, status: str) -> None:
        """The first call wins, so a later "cancelled" can't overwrite it."""
        if self.status is None:
            self.status = status

    async def save(self) -> bool:
        """Write the question and the reply in one transaction. Never raises."""
        if self._saved:
            return self._save_ok
        self._saved = True
        self.finish(CANCELLED)
        duration_ms = round((time.monotonic() - self.started) * 1000)
        usage_ms = self.think_ms + duration_ms
        try:
            async with self.sessions() as db:
                if self.replaces:
                    if self.status not in {COMPLETE, NO_ANSWER} or not self.answer:
                        return False
                    changed = await db.execute(
                        update(ChatMessageRow)
                        .where(ChatMessageRow.conversation_id == self.conversation_id,
                               ChatMessageRow.message_id == self.replaces,
                               ChatMessageRow.role == "assistant")
                        .values(message_id=self.message_id, content=self.answer, status=self.status,
                                model=self.model, document_ids=self.used_ids, sources=self.sources,
                                # response times use the new answer's own time, and the extra
                                # time joins the turn's time in chat
                                duration_ms=duration_ms,
                                usage_ms=func.coalesce(ChatMessageRow.usage_ms, 0) + usage_ms)
                        .returning(ChatMessageRow.id)
                    )
                    if changed.scalar_one_or_none() is None:
                        return False
                    # like a new turn: the chat's time grows and the next think time starts now
                    await db.execute(
                        update(ChatConversation)
                        .where(ChatConversation.id == self.conversation_id,
                               ChatConversation.user_id == self.user_id)
                        .values(updated_at=func.now(),
                                usage_ms=ChatConversation.usage_ms + usage_ms)
                    )
                    await db.commit()
                    self._save_ok = True
                    return True
                # added in this order, so the question gets the lower id
                db.add_all(
                    [
                        ChatMessageRow(
                            conversation_id=self.conversation_id,
                            role="user",
                            content=self.question,
                            status=COMPLETE,
                            document_ids=self.attached_ids,
                            topic=classify(self.question),
                        ),
                        ChatMessageRow(
                            conversation_id=self.conversation_id,
                            message_id=self.message_id,
                            role="assistant",
                            content=self.answer,
                            status=self.status,
                            model=self.model,
                            document_ids=self.used_ids,
                            sources=self.sources,
                            duration_ms=duration_ms,
                            usage_ms=usage_ms,
                        ),
                    ]
                )
                await db.execute(
                    update(ChatConversation)
                    .where(
                        ChatConversation.id == self.conversation_id,
                        ChatConversation.user_id == self.user_id,
                    )
                    .values(
                        updated_at=func.now(),
                        model=self.model,
                        message_count=ChatConversation.message_count + 2,
                        usage_ms=ChatConversation.usage_ms + usage_ms,
                    )
                )
                await db.commit()
                self._save_ok = True
        except Exception:
            # no exception text: it can contain the question
            LOG.warning("Could not save chat history")
        return self._save_ok


async def save(transcript: ChatTranscript) -> bool:
    """Shielded, so a client disconnect can't cancel the write halfway."""
    task = asyncio.ensure_future(transcript.save())
    _pending.add(task)
    task.add_done_callback(_pending.discard)
    return await asyncio.shield(task)


async def recorded(stream: AsyncIterator[str], transcript: ChatTranscript) -> AsyncIterator[str]:
    """Pass the stream through unchanged, then save the turn however it ended."""
    reader = SseReader()
    done = None
    try:
        async for chunk in stream:
            transcript.observe(chunk)
            if not transcript.require_save:
                yield chunk
                continue
            for event in reader.feed(chunk):
                if event.get("type") == "done":
                    done = event
                else:
                    yield f"data: {json.dumps(event)}\n\n"
        saved = await save(transcript)
        if transcript.require_save:
            if not saved:
                yield (
                    'data: {"type":"error","message":"Your answer could not be saved. '
                    'Keep this page open to preserve it."}\n\n'
                )
            elif done:
                yield f"data: {json.dumps(done)}\n\n"
    finally:
        # no done/error seen means the client went away mid-reply
        transcript.finish(CANCELLED)
        await save(transcript)
