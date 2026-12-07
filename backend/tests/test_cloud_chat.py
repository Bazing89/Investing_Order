"""The reply stream, with a stand-in for the Azure OpenAI client."""

import asyncio
import json
from types import SimpleNamespace

import httpx2
import pytest
from fastapi import HTTPException
from openai import RateLimitError

from app.api.routes import cloud_chat
from app.core.config import Settings

URL = "https://example.openai.azure.com/openai/v1/"
SETTINGS = Settings(_env_file=None, azure_openai_base_url=URL, azure_openai_api_key="key")
LIMITED = RateLimitError(
    "slow down", response=httpx2.Response(429, request=httpx2.Request("POST", URL)), body=None
)


def chunk(content: str, finish: str | None = None) -> SimpleNamespace:
    delta = SimpleNamespace(content=content)
    return SimpleNamespace(choices=[SimpleNamespace(delta=delta, finish_reason=finish)])


class Client:
    """Stands in for AsyncOpenAI: replies with `reply` (chunks, or an error to raise)."""

    reply: list | Exception = []
    sent: dict = {}

    def __init__(self, **options) -> None:
        Client.sent = {"options": options}
        self.chat = SimpleNamespace(completions=self)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *error) -> None:
        pass

    async def create(self, **request):
        Client.sent["request"] = request
        if isinstance(Client.reply, Exception):
            raise Client.reply
        return self

    async def __aiter__(self):
        for item in Client.reply:
            yield item


def events(monkeypatch, reply, settings: Settings = SETTINGS) -> list[dict]:
    Client.reply = reply
    monkeypatch.setattr(cloud_chat, "AsyncOpenAI", Client)
    body = cloud_chat.ChatRequest(messages=[{"role": "user", "content": "Why piles?"}])

    async def read() -> list[dict]:
        response = await cloud_chat.chat(body, settings)
        return [json.loads(event.removeprefix("data: ")) async for event in response.body_iterator]

    return asyncio.run(read())


def test_the_reply_streams_from_the_azure_deployment(monkeypatch) -> None:
    got = events(monkeypatch, [chunk("Because "), chunk("clay.", "stop")])

    assert [e.get("content") for e in got] == ["Because ", "clay.", None]
    assert got[-1] == {"type": "done"}
    request = Client.sent["request"]
    assert (request["model"], request["max_completion_tokens"]) == ("gpt-chat-latest", 4096)
    assert "max_tokens" not in request
    assert Client.sent["options"]["base_url"] == URL


def system_prompt(monkeypatch, context: str) -> str:
    Client.reply = [chunk("ok", "stop")]
    monkeypatch.setattr(cloud_chat, "AsyncOpenAI", Client)
    body = cloud_chat.ChatRequest(messages=[{"role": "user", "content": "Why?"}], context=context)

    async def read() -> None:
        response = await cloud_chat.chat(body, SETTINGS)
        async for _ in response.body_iterator:
            pass

    asyncio.run(read())
    return Client.sent["request"]["messages"][0]["content"]


def test_with_sources_the_model_is_asked_to_cite_their_numbers(monkeypatch) -> None:
    prompt = system_prompt(monkeypatch, "[1] Source: a.md / Intro\nEmployee: Jane\nClay.")

    assert "like [1] or [2][3]" in prompt
    assert "never invent one" in prompt
    # attached files and persona profiles have no number
    assert "A source without a number is cited by its name" in prompt
    assert prompt.endswith("[1] Source: a.md / Intro\nEmployee: Jane\nClay.")


def test_without_sources_there_is_nothing_to_cite(monkeypatch) -> None:
    prompt = system_prompt(monkeypatch, "")

    assert "[1]" not in prompt
    assert "No employee documents" in prompt


@pytest.mark.parametrize(
    ("reply", "message"),
    [
        (LIMITED, "rate limit"),
        ([chunk("Because", "length")], "could not finish"),
        ([chunk("Because")], "closed the stream"),
    ],
)
def test_provider_errors_end_the_stream_with_a_message(monkeypatch, reply, message) -> None:
    last = events(monkeypatch, reply)[-1]
    assert last["type"] == "error"
    assert message in last["message"]


def test_without_azure_settings_the_chat_is_unavailable(monkeypatch) -> None:
    with pytest.raises(HTTPException) as error:
        events(monkeypatch, [], Settings(_env_file=None))
    assert error.value.status_code == 503
