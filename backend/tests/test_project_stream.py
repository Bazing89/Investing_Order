import uuid
from unittest.mock import AsyncMock

import pytest

from app.services.ChatStorage.transcript import ChatTranscript, recorded


@pytest.mark.asyncio
@pytest.mark.parametrize("saved", [True, False])
async def test_project_completion_waits_for_save(saved):
    transcript = ChatTranscript(
        sessions=None,
        user_id=uuid.uuid4(),
        conversation_id=uuid.uuid4(),
        message_id=uuid.uuid4(),
        question="Question",
        model="test",
        require_save=True,
    )
    transcript.save = AsyncMock(return_value=saved)

    async def stream():
        yield 'data: {"type":"token","content":"Answer"}\n\n'
        yield 'data: {"type":"done"}\n\n'

    reply = recorded(stream(), transcript)
    assert "Answer" in await anext(reply)
    transcript.save.assert_not_awaited()
    terminal = await anext(reply)
    transcript.save.assert_awaited()
    assert ('"type": "done"' in terminal) == saved
    assert ("could not be saved" in terminal) != saved
    await reply.aclose()
