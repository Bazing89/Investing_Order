import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import update

from app.api.deps import CurrentUser, DbSession
from app.models import ChatConversation
from app.schemas import ChatDetail, ChatList, ChatPersona, ChatRename, ChatSummary
from app.schemas.schemas import ProjectAssignment
from app.services.ChatStorage import history
from app.services.ChatStorage.projects import own_project

router = APIRouter(prefix="/chats", tags=["chats"])


# your saved chats, most recently used first. pass next_cursor as ?before= for the next page
@router.get("", response_model=ChatList)
async def list_chats(
    current_user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    before: str | None = None,
    project_id: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    # only the chats with this persona (its id), or "none" for the chats with all documents
    persona: Annotated[str | None, Query(pattern=r"^(none|[1-9][0-9]{0,17})$")] = None,
) -> ChatList:
    wanted = persona if persona in (None, "none") else int(persona)
    return await history.list_chats(db, current_user, limit, before, project_id, q, wanted)


# who your saved chats are with and how many each, most recently used first. declared before
# /{chat_id}, which would otherwise take "personas" for a chat id
@router.get("/personas", response_model=list[ChatPersona])
async def list_chat_personas(current_user: CurrentUser, db: DbSession) -> list[ChatPersona]:
    return await history.chat_personas(db, current_user)


@router.put("/{chat_id}/project", response_model=ChatSummary)
async def file_chat(
    chat_id: uuid.UUID, body: ProjectAssignment, current_user: CurrentUser, db: DbSession
) -> ChatConversation:
    if body.project_id is not None:
        await own_project(db, current_user.user_id, body.project_id)
    chat = await db.scalar(
        update(ChatConversation)
        .where(ChatConversation.id == chat_id, ChatConversation.user_id == current_user.user_id)
        .values(project_id=body.project_id)
        .returning(ChatConversation)
    )
    if chat is None:
        raise HTTPException(404, "Conversation not found")
    await db.commit()
    return chat


# one chat with all its messages, 404 if it isn't yours
@router.get("/{chat_id}", response_model=ChatDetail)
async def get_chat(chat_id: uuid.UUID, current_user: CurrentUser, db: DbSession) -> ChatDetail:
    return await history.get_chat(db, current_user, chat_id)


@router.patch("/{chat_id}", response_model=ChatSummary)
async def rename_chat(
    chat_id: uuid.UUID, body: ChatRename, current_user: CurrentUser, db: DbSession
) -> ChatConversation:
    chat = await history.own_chat(db, current_user, chat_id)
    chat.title = body.title
    await db.commit()
    return chat


# Messages cascade with the chat, removing its contribution to analytics too.
@router.delete("/{chat_id}", status_code=204)
async def delete_chat(chat_id: uuid.UUID, current_user: CurrentUser, db: DbSession) -> Response:
    chat = await history.own_chat(db, current_user, chat_id)
    await db.delete(chat)
    await db.commit()
    return Response(status_code=204)


# clears all of your own history
@router.delete("", status_code=204)
async def delete_all_chats(current_user: CurrentUser, db: DbSession) -> Response:
    await history.delete_all(db, current_user)
    return Response(status_code=204)
