import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding, Embeddings

from app.core.config import Settings
from app.services.ingestion.embedder import EmbeddingError, azure_embeddings, embed_texts

URL = "https://example.openai.azure.com/openai/v1/"


class Failing(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("Azure said no")

    def embed_query(self, text: str) -> list[float]:
        raise RuntimeError("Azure said no")


def test_a_failing_service_is_an_error_safe_to_show() -> None:
    with pytest.raises(EmbeddingError, match="try again later"):
        embed_texts(Failing(), ["chunk"])


def test_vectors_of_the_wrong_size_are_rejected() -> None:
    with pytest.raises(EmbeddingError, match="1536"):
        embed_texts(DeterministicFakeEmbedding(size=8), ["chunk"])


def test_a_missing_key_is_a_clear_error() -> None:
    with pytest.raises(EmbeddingError, match="AZURE_OPENAI_API_KEY"):
        azure_embeddings(Settings(_env_file=None, azure_openai_base_url=URL))


def test_the_deployment_is_called_without_a_size() -> None:
    # ada-002 rejects a dimensions setting, it always returns 1536 numbers
    settings = Settings(_env_file=None, azure_openai_base_url=URL, azure_openai_api_key="key")
    model = azure_embeddings(settings)
    assert (model.model, model.openai_api_base, model.dimensions) == (
        "text-embedding-ada-002",
        URL,
        None,
    )
