"""Turn chunk text into vectors with a LangChain embedding model.

Any LangChain Embeddings works, so tests pass a fake one and never call the API.
"""

from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings

from app.core.config import Settings
from app.models import EMBEDDING_DIM
from app.services import llm


class EmbeddingError(Exception):
    """The chunks couldn't be embedded. The message is safe to show to users."""


def azure_embeddings(settings: Settings) -> Embeddings:
    """The configured Azure OpenAI embedding deployment.

    Raises:
        EmbeddingError: If the endpoint or key isn't set.
    """
    key = llm.azure_key(settings)
    if key is None:
        raise EmbeddingError(f"Embedding is not set up. {llm.NOT_SET_UP}")
    return OpenAIEmbeddings(
        model=settings.embed_model,
        base_url=settings.azure_openai_base_url,
        api_key=key,
        timeout=60,  # without one a stuck call would wait forever
        # the SDK retries rate limits, timeouts and server errors, waiting as long as Azure asks
        max_retries=5,
        # send the text as it is: chunks are far below the model's limit, and checking the length
        # first would download a tokenizer
        check_embedding_ctx_length=False,
    )


def embed_texts(embeddings: Embeddings, texts: list[str]) -> list[list[float]]:
    """Embed texts. LangChain splits them into batches itself.

    Returns:
        One vector per text, in the same order.

    Raises:
        EmbeddingError: If the service fails (after its own retries), or sends back the wrong
            number or size of vectors.
    """
    try:
        vectors = embeddings.embed_documents(texts)
    except Exception as error:
        raise EmbeddingError("The embedding service failed, try again later") from error
    if len(vectors) != len(texts) or any(len(v) != EMBEDDING_DIM for v in vectors):
        raise EmbeddingError(f"The embedding service didn't return {EMBEDDING_DIM} numbers")
    return vectors
