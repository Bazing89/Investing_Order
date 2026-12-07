"""Turn text into vectors with the configured embedding model (Gemini API)."""

import math
import time

import httpx

from config import get_settings

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents"
RETRY_STATUSES = {429, 500, 503}  # rate limited or temporarily unavailable
MAX_ATTEMPTS = 6


class EmbeddingError(Exception):
    """The embedding API failed or returned something unexpected."""


def normalize(vector: list[float]) -> list[float]:
    """Scale to length 1. gemini-embedding-001 needs this for sizes below 3072."""
    length = math.sqrt(sum(x * x for x in vector))
    return [x / length for x in vector]


def estimate_tokens(texts: list[str]) -> int:
    """Rough token count, only used to stay under the per-minute token limit."""
    return int(sum(len(t.split()) for t in texts) * 1.4) + 10


class Embedder:
    def __init__(self) -> None:
        settings = get_settings()
        self.model = settings.embed_model
        self.dim = settings.embed_dim
        self.batch_size = settings.embed_batch_size
        self.min_gap = 60 / settings.requests_per_minute
        self.tokens_per_minute = settings.tokens_per_minute
        self.url = API_URL.format(model=self.model)
        self.client = httpx.Client(
            headers={"x-goog-api-key": settings.embed_api_key.get_secret_value()}, timeout=120
        )
        self.last_call = float("-inf")  # no call yet, so the first one never waits
        self.recent: list[tuple[float, int]] = []  # (time, tokens) of calls in the last minute

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed chunks, batch_size texts per request."""
        return self._embed_many(texts, "RETRIEVAL_DOCUMENT")

    def embed_queries(self, texts: list[str]) -> list[list[float]]:
        """Embed questions, batch_size texts per request."""
        return self._embed_many(texts, "RETRIEVAL_QUERY")

    def embed_query(self, text: str) -> list[float]:
        return self._call([text], "RETRIEVAL_QUERY")[0]

    def _embed_many(self, texts: list[str], task_type: str) -> list[list[float]]:
        vectors = []
        for i in range(0, len(texts), self.batch_size):
            vectors += self._call(texts[i : i + self.batch_size], task_type)
        return vectors

    def _wait_for_quota(self, tokens: int) -> None:
        """Sleep until another call fits under the requests- and tokens-per-minute limits."""
        while True:
            now = time.monotonic()
            self.recent = [(t, n) for t, n in self.recent if now - t < 60]
            wait = self.min_gap - (now - self.last_call)
            if self.recent and sum(n for _, n in self.recent) + tokens > self.tokens_per_minute:
                wait = max(wait, 60 - (now - self.recent[0][0]))
            if wait <= 0:
                return
            time.sleep(wait)

    def _call(self, texts: list[str], task_type: str) -> list[list[float]]:
        body = {
            "requests": [
                {
                    "model": f"models/{self.model}",
                    "content": {"parts": [{"text": text}]},
                    "taskType": task_type,
                    "outputDimensionality": self.dim,
                }
                for text in texts
            ]
        }
        tokens = estimate_tokens(texts)
        for attempt in range(MAX_ATTEMPTS):
            self._wait_for_quota(tokens)
            self.last_call = time.monotonic()
            self.recent.append((self.last_call, tokens))
            try:
                response = self.client.post(self.url, json=body)
            except httpx.TransportError as error:  # network problem or timeout
                problem = f"{type(error).__name__}: {error}"
            else:
                if response.status_code == 200:
                    return self._vectors(response.json(), len(texts))
                if response.status_code not in RETRY_STATUSES:
                    raise EmbeddingError(f"HTTP {response.status_code}: {response.text[:300]}")
                problem = f"HTTP {response.status_code}"
            if attempt + 1 < MAX_ATTEMPTS:
                wait = min(120, 10 * 2**attempt)
                print(f"  {problem}, retrying in {wait}s (attempt {attempt + 1})", flush=True)
                time.sleep(wait)
        raise EmbeddingError(f"Gave up after {MAX_ATTEMPTS} attempts ({problem})")

    def _vectors(self, data: dict, expected: int) -> list[list[float]]:
        vectors = [item["values"] for item in data.get("embeddings", [])]
        if len(vectors) != expected:
            raise EmbeddingError(f"Expected {expected} vectors, got {len(vectors)}")
        if any(len(v) != self.dim for v in vectors):
            raise EmbeddingError(f"Expected {self.dim} dimensions; check EMBED_DIM")
        return [normalize(v) for v in vectors]


if __name__ == "__main__":
    vector = Embedder().embed_query("Why did Bob vote against bidding on Stonegate?")
    length = math.sqrt(sum(x * x for x in vector))
    print(f"{len(vector)} dimensions, length {length:.4f}, first values {vector[:3]}")
