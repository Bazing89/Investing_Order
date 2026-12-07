"""History failure handling without a running database or model provider."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.api.routes import chat, cloud_chat
from app.core.config import Settings
from app.models import ChatConversation
from app.schemas import ChatRequest
from app.services.ChatStorage import conversations


@pytest.mark.asyncio
@pytest.mark.parametrize("owner_kind", ["missing", "self", "other", "unavailable"])
async def test_claim_failure_checks_owner_before_answering(monkeypatch, owner_kind):
    user_id, chat_id = uuid.uuid4(), uuid.uuid4()
    db = AsyncMock()
    sessions = MagicMock()
    ownership_db = sessions.return_value.__aenter__.return_value
    ownership_db.get = AsyncMock()
    if owner_kind == "unavailable":
        ownership_db.get.side_effect = RuntimeError("read failed")
    else:
        ownership_db.get.return_value = (
            None
            if owner_kind == "missing"
            else SimpleNamespace(
                user_id=user_id if owner_kind == "self" else uuid.uuid4(),
                persona_id=None,
                project_id=None,
            )
        )
    monkeypatch.setattr(conversations, "claim", AsyncMock(side_effect=RuntimeError("write failed")))
    save = AsyncMock()
    monkeypatch.setattr(chat, "save", save)
    model = AsyncMock(
        return_value=chat.events_response(
            chat.fixed_events({"type": "token", "content": "Still answering"}, {"type": "done"})
        )
    )
    monkeypatch.setattr(cloud_chat, "chat", model)

    async def ask():
        return await chat.chat(
            request=ChatRequest(
                messages=[{"role": "user", "content": "Why piles?"}],
                conversation_id=chat_id,
            ),
            current_user=SimpleNamespace(user_id=user_id),
            db=db,
            sessions=sessions,
            settings=Settings(chat_history_enabled=True),
            search=None,
        )

    if owner_kind in {"other", "unavailable"}:
        with pytest.raises(HTTPException) as error:
            await ask()
        assert error.value.status_code == (404 if owner_kind == "other" else 503)
        model.assert_not_called()
    else:
        response = await ask()
        body = "".join([chunk async for chunk in response.body_iterator])
        assert "Still answering" in body
        model.assert_awaited_once()
    ownership_db.get.assert_awaited_once_with(ChatConversation, chat_id)
    save.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["execute", "commit"])
async def test_claim_rolls_back_a_failed_write(stage):
    db = AsyncMock()
    getattr(db, stage).side_effect = RuntimeError("write failed")
    with pytest.raises(RuntimeError, match="write failed"):
        await conversations.claim(db, uuid.uuid4(), uuid.uuid4(), "Why piles?", "gpt-5.5")
    db.rollback.assert_awaited_once()
    db.get.assert_not_called()
