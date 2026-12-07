import json
import logging
import re
import uuid
from collections.abc import AsyncIterator, Awaitable
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import CurrentUser, DbSession, get_current_user
from app.api.routes import cloud_chat
from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.models import ChatConversation, ChatMessageRow, Document, Section, User
from app.schemas import ChatRequest
from app.services import persona_agent
from app.services.access_changes import UNAVAILABLE
from app.services.ChatStorage import conversations, status
from app.services.ChatStorage.transcript import ChatTranscript, recorded, save
from app.services.document_access import visible_to
from app.services.persona_access import visible_persona
from app.services.retrieval import Search, SearchError, Source, get_search

router = APIRouter(tags=["chat"], dependencies=[Depends(get_current_user)])
LOG = logging.getLogger(__name__)
NO_ANSWER = (
    "I couldn't find anything about that in the documents available to you, "
    "so I can't answer it from them."
)
NOT_PROCESSED = "The attached documents haven't been processed yet, so there's nothing to read."
SEARCH_DOWN = "Document search is unavailable, try again later"  # like retrieval's SearchError
MAX_MESSAGE_CHARS = 20000  # the longest message cloud_chat.ChatMessage accepts
# an inline citation like " [2]" in an earlier reply. Every turn numbers its sources from 1
# again, so an old [2] would point the model (and the chat page) at the wrong source.
OLD_CITATION = re.compile(r" ?\[\d{1,2}\](?![(:])")
# code blocks (a fence starting a line, maybe indented in a list, to the closing fence or the
# end) and inline code,
# which keep their brackets. The same rule the chat page uses (AnswerBody.tsx). Captured, so
# re.split puts the code parts at odd indexes.
CODE = re.compile(r"((?:^|\n)[ \t]*(?:```|~~~)[\s\S]*?(?:\n[ \t]*(?:```|~~~)[^\n]*|\Z)|`[^`\n]*`)")


def without_citations(reply: str) -> str:
    parts = CODE.split(reply)
    return "".join(part if i % 2 else OLD_CITATION.sub("", part) for i, part in enumerate(parts))


EXCERPT_CHARS = 280


def plain_text(text: str) -> str:
    """Markdown as one plain line: heading, quote and table marks become spaces, bold and code
    marks go, and runs of whitespace collapse."""
    return " ".join(re.sub(r"[#>|]+", " ", re.sub(r"[*`]+", "", text)).split())


def excerpt(text: str, heading: str = "") -> str:
    """The start of a source's text, for the preview a citation shows on hover. A section that
    starts by repeating its heading skips it (the preview already shows the heading), and it's
    cut at a word, so it reads like a quote."""
    plain, title = plain_text(text), plain_text(heading)
    # only a whole heading: "Budget" mustn't eat the start of "Budgeted"
    if title and plain.startswith(title) and not plain[len(title) : len(title) + 1].isalnum():
        plain = plain[len(title) :].lstrip(" :.-—")
    if len(plain) <= EXCERPT_CHARS:
        return plain
    return plain[:EXCERPT_CHARS].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


def sse(event: dict) -> str:
    """Format one event the way the chat page reads it: a JSON "data:" line, blank line."""
    return f"data: {json.dumps(event)}\n\n"


def metadata(
    answered: bool, sources: list[Source], conversation_id: uuid.UUID, message_id: uuid.UUID
) -> dict:
    """The first event of a searched answer: ids, whether it is answered, and its sources."""
    return {
        "type": "metadata",
        # the same ids as the saved chat message
        "conversation_id": str(conversation_id),
        "message_id": str(message_id),
        "answered": answered,
        "sources": [
            {
                "rank": s.rank,
                "score": round(s.score, 4),
                "document_id": s.document_id,
                # all of them for a summary, so history can check every one (history.py)
                "document_ids": list(s.document_ids),
                "filename": s.filename,
                "section": s.section,
                "excerpt": excerpt(s.text, s.section),
            }
            for s in sources
        ],
    }


def source_text(source: Source) -> str:
    """One retrieved section, like an attached document plus whose document it is. It starts
    with its rank in brackets, the same number the chat page shows on its source card, so the
    model can cite it inline as [n]."""
    return (
        f"[{source.rank}] Source: {source.filename} / {source.section}\n"
        f"Employee: {source.persona}\n{source.text}"
    )


def events_response(events: AsyncIterator[str]) -> StreamingResponse:
    return StreamingResponse(
        events,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def fixed_events(*events: dict) -> AsyncIterator[str]:
    for event in events:
        yield sse(event)


async def after_event(first: dict, reply: StreamingResponse) -> AsyncIterator[str]:
    """Send one event, then the model's reply stream unchanged."""
    yield sse(first)
    async for chunk in reply.body_iterator:
        yield chunk


# cuts the texts so together they fit in max_chars (counting the blank line between them).
# every text gets an equal share, but small ones only take what they need and their leftover
# goes to the bigger ones, so one big file can't push the others out. keeps the order
def fit_to_budget(texts: list[str], max_chars: int) -> list[str]:
    left = max_chars - 2 * (len(texts) - 1)  # the "\n\n" separators count too
    budget = [0] * len(texts)
    smallest_first = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    for position, i in enumerate(smallest_first):
        budget[i] = min(len(texts[i]), max(left, 0) // (len(texts) - position))
        left -= budget[i]
    return [text[:size] for text, size in zip(texts, budget, strict=True)]


# the text of each document the user picked, only ones they're allowed to read, and which
# documents those texts came from (same order). ([], []) when none of them are processed yet.
# fitting them into the limit waits until the search results are in
async def load_context(
    db: AsyncSession, user: User, document_ids: list[int]
) -> tuple[list[str], list[int]]:
    allowed = await db.scalars(
        select(Document.id).where(Document.id.in_(document_ids), visible_to(user))
    )
    # same 404 whether it doesn't exist or you can't see it, so ids can't be probed
    if set(allowed) != set(document_ids):
        raise HTTPException(status_code=404, detail="Document not found")
    rows = await db.execute(
        select(Document.id, Document.filename, Section.heading, Section.content)
        .join(Section, Section.document_id == Document.id)
        .where(Document.id.in_(document_ids), Document.status == "indexed", Document.searchable)
        .order_by(Document.id, Section.ordinal)
    )
    per_document: dict[int, list[str]] = {}
    for doc_id, name, heading, content in rows:
        per_document.setdefault(doc_id, []).append(f"Source: {name} / {heading}\n{content}")
    return ["\n\n".join(parts) for parts in per_document.values()], list(per_document)


# claims the conversation for this user and returns the transcript that saves this turn
# None when history is off, or when saving failed (the chat still answers, just unsaved)
# someone else's conversation is a 404 before any model call, so ids can't be probed
async def start_transcript(
    sessions: async_sessionmaker[AsyncSession],
    settings: Settings,
    user: User,
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    question: str,
    model: str,
    *,
    persona_id: int | None = None,
    project_id: uuid.UUID | None = None,
) -> ChatTranscript | None:
    if not settings.chat_history_enabled:
        if project_id is not None:
            raise HTTPException(409, "Chat history must be enabled to save a project chat")
        return None
    try:
        # its own session: a failed claim rolls back, and rolling back the request's session
        # would unload the logged in user, so the next access check would crash with a 500
        async with sessions() as claim_db:
            conversation = await conversations.claim(
                claim_db,
                conversation_id,
                user.user_id,
                question,
                model,
                persona_id=persona_id,
                project_id=project_id,
            )
    except HTTPException:
        raise
    except Exception:
        if project_id is not None:
            raise HTTPException(503, "Could not save the project chat") from None
        # a failed history write must not stop the answer. the ownership check still runs,
        # in a fresh session because the claim's transaction may be aborted
        LOG.warning("Could not initialize chat history")
        try:
            async with sessions() as ownership_db:
                owner = await ownership_db.get(ChatConversation, conversation_id)
        except Exception:
            LOG.warning("Could not verify chat ownership")
            raise HTTPException(status_code=503, detail="Could not verify conversation") from None
        if owner is not None and owner.user_id != user.user_id:
            raise HTTPException(status_code=404, detail="Conversation not found") from None
        if owner is not None and owner.persona_id != persona_id:
            # the same race as below (another first turn saved it with a different persona)
            raise HTTPException(
                status_code=409, detail="This chat is with a different persona"
            ) from None
        if owner is not None and owner.project_id is not None:
            raise HTTPException(503, "Could not save the project chat. Please retry.") from None
        # no transcript: nothing gets saved against a conversation that wasn't claimed
        return None
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conversation.persona_id != persona_id:
        # two first turns of a new chat raced with different personas: the chat keeps the one
        # saved first, and this turn is refused before it searches anything
        raise HTTPException(status_code=409, detail="This chat is with a different persona")
    return ChatTranscript(
        require_save=conversation.project_id is not None,
        sessions=sessions,
        user_id=user.user_id,
        conversation_id=conversation_id,
        message_id=message_id,
        question=question,
        model=model,
        think_ms=conversations.think_ms(
            conversation, timedelta(minutes=settings.chat_idle_minutes)
        ),
    )


# the persona this turn searches. a chat the user already has keeps the persona it started
# with (None = all documents) on every turn, so a later turn can't switch it, and leaving
# persona_id out can't widen the search to every document. someone else's chat id is left
# to the claim, which turns it into a 404
async def chat_persona(db: AsyncSession, user: User, request: ChatRequest) -> int | None:
    if request.conversation_id is None:
        return request.persona_id
    saved = await db.get(ChatConversation, request.conversation_id)
    if saved is None or saved.user_id != user.user_id:
        return request.persona_id
    if request.persona_id is not None and request.persona_id != saved.persona_id:
        raise HTTPException(status_code=409, detail="This chat is with a different persona")
    return saved.persona_id


# earlier messages in the shape cloud_chat accepts: blank ones dropped, long ones cut,
# otherwise one bad saved reply would crash every later turn of that chat with a 500.
# old citation numbers are taken out of earlier replies, since they meant that turn's sources
def usable(messages: list[dict]) -> list[dict]:
    kept = []
    for m in messages:
        content = m["content"]
        if m["role"] == "assistant":
            content = without_citations(content)
        if content.strip():
            kept.append({"role": m["role"], "content": content[:MAX_MESSAGE_CHARS]})
    return kept


# the last `limit` earlier messages of the user's saved chat, oldest first
# replies that failed or were cut off are left out, the model shouldn't build on half answers
async def saved_history(
    db: AsyncSession, conversation_id: uuid.UUID, user_id: uuid.UUID, limit: int,
    before_id: int | None = None,
) -> list[dict]:
    if limit == 0:
        return []
    rows = await db.execute(
        select(ChatMessageRow.role, ChatMessageRow.content)
        .join(ChatConversation, ChatConversation.id == ChatMessageRow.conversation_id)
        .where(
            ChatMessageRow.conversation_id == conversation_id,
            # the claim already checked the owner, this makes sure no one else's chat leaks in
            ChatConversation.user_id == user_id,
            ChatMessageRow.id < before_id if before_id is not None else True,
            ChatMessageRow.status.notin_([status.ERROR, status.CANCELLED]),
        )
        .order_by(ChatMessageRow.id.desc())
        .limit(limit)
    )
    return usable([{"role": role, "content": content} for role, content in reversed(rows.all())])


@router.post("/chat")
async def chat(
    request: ChatRequest,
    current_user: CurrentUser,
    db: DbSession,
    sessions: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
    settings: Annotated[Settings, Depends(get_settings)],
    search: Annotated[Search | None, Depends(get_search)],
) -> StreamingResponse:
    model = settings.chat_model
    question = request.messages[-1].content
    # no id from the client: the question is still saved (and counted), as its own chat
    conversation_id = request.conversation_id or uuid.uuid4()
    message_id = uuid.uuid4()
    persona_id = await chat_persona(db, current_user, request)
    briefing = None  # the agent's instructions, None when it doesn't plan this chat's searches
    if persona_id is not None:
        # checked on every turn, so a persona whose access was revoked stops answering right
        # away. before anything is saved or searched, so a persona you can't see is just a 404
        persona = await visible_persona(db, current_user, persona_id)
        if persona.published_at is None:
            # its owner and contributors can see a draft, but only published personas answer.
            # so chats only ever hold published ones, and a draft nobody published can always
            # be deleted (a persona people chatted with can only be unpublished)
            raise HTTPException(status_code=409, detail="This persona isn't published")
        if persona.paused_at is not None:
            # an access change left someone who sees it unable to open one of its sources
            # (access_changes.py). it answers again once that's fixed
            raise HTTPException(status_code=409, detail=UNAVAILABLE)
        if settings.agent_enabled and search is not None:
            # read now: the request's session is closed before the reply streams
            briefing = await persona_agent.briefing(db, persona)
    document_ids = request.document_ids
    before_id = None
    if request.regenerate_message_id and settings.chat_history_enabled:
        rows = select(ChatMessageRow).where(ChatMessageRow.conversation_id == conversation_id)
        reply = await db.scalar(rows.join(ChatConversation).where(
            ChatConversation.user_id == current_user.user_id,
            ChatMessageRow.message_id == request.regenerate_message_id,
            ChatMessageRow.role == "assistant",
        ))
        if reply is None:
            raise HTTPException(409, "Reload the chat to get the current response")
        prompt = await db.scalar(rows.where(ChatMessageRow.id < reply.id)
                                 .order_by(ChatMessageRow.id.desc()).limit(1))
        if prompt is None or prompt.role != "user":
            raise HTTPException(409, "The original question is unavailable")
        question, document_ids, before_id = prompt.content, prompt.document_ids, prompt.id
    attached, attached_ids = [], []
    if document_ids:
        # before the claim saves the chat, so a first turn with a document you can't see (404)
        # leaves no chat behind that's stuck with this turn's persona
        attached, attached_ids = await load_context(db, current_user, document_ids)
    # ends the login check's transaction so its connection goes back to the pool before the
    # claim takes one. holding both let busy chats block each other and fail with a 503.
    # expire_on_commit is off, so current_user keeps its loaded fields
    await db.commit()
    transcript = await start_transcript(
        sessions,
        settings,
        current_user,
        conversation_id,
        message_id,
        question,
        model,
        persona_id=persona_id,
        project_id=request.project_id,
    )

    if request.regenerate_message_id and settings.chat_history_enabled:
        if transcript is None:
            raise HTTPException(503, "Could not save the regenerated answer")
        transcript.replaces = request.regenerate_message_id
        transcript.require_save = True

    # an existing saved chat (the client sent its id) gets its earlier messages from the
    # database, so the client can't change them. otherwise (no id, history off, or not saved)
    # the earlier messages the client sent, the last few the same way
    limit = settings.chat_history_messages
    if transcript and request.conversation_id:
        history = await saved_history(db, conversation_id, current_user.user_id, limit, before_id)
    else:
        earlier = [message.model_dump() for message in request.messages[:-1]]
        history = usable(earlier[-limit:] if limit else [])
    messages = [*history, {"role": "user", "content": question}]
    # done with the request's session: give the connection back before the reply streams
    # (current_user keeps its loaded fields, everything below uses its own connection)
    await db.close()

    def respond(stream: AsyncIterator[str], outcome: str | None = None) -> StreamingResponse:
        if transcript is None:
            return events_response(stream)
        if outcome:
            transcript.finish(outcome)
        return events_response(recorded(stream, transcript))

    if document_ids:
        # only after load_context, so ids the user can't see (404) are never saved.
        # the question keeps everything that was attached
        if transcript:
            transcript.attached(document_ids)
            transcript.used_ids = attached_ids
        if not attached:
            # nothing readable yet: say so instead of letting the model answer from nothing
            return respond(fixed_events({"type": "error", "message": NOT_PROCESSED}), status.ERROR)

    # the reply to what the search found (None: nothing was searched), and its outcome when
    # that isn't up to the stream
    async def reply_to(sources: list[Source] | None) -> tuple[AsyncIterator[str], str | None]:
        found: list[Source] = []
        if sources is not None:
            top_score = max((s.score for s in sources), default=0.0)
            LOG.info("chat search: %s sources, top score %.3f", len(sources), top_score)
            if top_score >= settings.similarity_cutoff:
                found = sources
            elif not attached:
                # nothing relevant enough and nothing attached: a fixed reply, no model call
                no_answer = fixed_events(
                    metadata(False, [], conversation_id, message_id),
                    {"type": "token", "content": NO_ANSWER},
                    {"type": "done"},
                )
                return no_answer, status.NO_ANSWER

        # attached documents first, then the sections the search found. every attachment and
        # every section gets a fair share of the limit, so one big text can't push the rest out
        texts = fit_to_budget(
            [*attached, *(source_text(s) for s in found)], settings.max_context_chars
        )
        context = "\n\n".join(text for text in texts if text)
        # only what the model actually got counts as the answer's sources: not attachments still
        # processing, and nothing the limit cut to nothing, so a reply never cites what it never
        # saw
        read = [doc for doc, text in zip(attached_ids, texts, strict=False) if text]
        cited = [s for s, text in zip(found, texts[len(attached) :], strict=True) if text]
        first_event = metadata(True, cited, conversation_id, message_id)
        if transcript:
            transcript.searched([*read, *(d for s in cited for d in s.document_ids)])

        body = cloud_chat.ChatRequest(messages=messages, context=context)
        reply = await cloud_chat.chat(body, settings)
        return after_event(first_event, reply), None

    def find(query: str) -> Awaitable[list[Source]]:
        return search(current_user, query, request.employee_id, persona_id=persona_id)

    # a persona chat searches while the reply streams: the agent plans its searches first
    # (persona_agent.py) and says what it's searching as it goes. with the agent off it's one
    # search of the question, the same way, so persona chats have one set of error rules
    async def researched() -> AsyncIterator[str]:
        research = persona_agent.Research(settings, briefing, messages, find)
        try:
            async for query in research.run():
                yield sse({"type": "status", "message": f"Searching: {query}"})
        except Exception as error:
            # the reply already started, so any error (a dropped database connection too) ends
            # it with an error event, which saves the turn as an error, not as cancelled. only
            # a SearchError's message is safe to show. a search that failed after others found
            # something still answers from those
            LOG.warning("Persona chat search failed: %s", type(error).__name__)
            if not attached and not research.sources:
                shown = str(error) if isinstance(error, SearchError) else SEARCH_DOWN
                yield sse({"type": "error", "message": shown})
                return
        try:
            stream, outcome = await reply_to(research.sources)
        except HTTPException as error:
            # missing api key. the reply already started, so it ends with the error
            yield sse({"type": "error", "message": error.detail})
            return
        if transcript and outcome:
            transcript.finish(outcome)
        async for chunk in stream:
            yield chunk

    if persona_id is not None and search is not None:
        return respond(researched())
    # a chat with one employee always searches them, and attached documents add to what it
    # finds. a plain chat answers from its attachments alone, so asking it to summarize one file
    # doesn't pull in other documents
    scoped = request.employee_id is not None
    sources = None
    if search is not None and (scoped or not attached):
        try:
            sources = await find(question)
        except SearchError as error:
            if not attached:
                return respond(fixed_events({"type": "error", "message": str(error)}), status.ERROR)
            # the attached documents are ready, so they still answer when the search is down
            LOG.warning("Chat search failed, answering from the attached documents")
            sources = []
    try:
        stream, outcome = await reply_to(sources)
    except HTTPException:
        # missing api key: no stream to watch, so save the failed turn here
        if transcript:
            transcript.finish(status.ERROR)
            await save(transcript)
        raise
    return respond(stream, outcome)
