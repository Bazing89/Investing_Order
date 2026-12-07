"""The Azure OpenAI connection every AI feature uses: chat, the interview agent, embeddings."""

from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from app.core.config import Settings

NOT_SET_UP = "Set AZURE_OPENAI_BASE_URL and AZURE_OPENAI_API_KEY in backend/.env and restart."


def azure_key(settings: Settings) -> str | None:
    """The API key, or None when the endpoint or the key is missing."""
    key = settings.azure_openai_api_key.get_secret_value().strip()
    return key if key and settings.azure_openai_base_url else None


def chat_model(
    settings: Settings, *, max_retries: int = 2, timeout: float = 60,
    max_tokens: int | None = None,
) -> BaseChatModel:
    key = azure_key(settings)
    if key is None:
        raise RuntimeError(NOT_SET_UP)
    return ChatOpenAI(
        model=settings.chat_model,
        base_url=settings.azure_openai_base_url,
        api_key=key,
        timeout=timeout,
        max_retries=max_retries,
        max_tokens=max_tokens,
    )
