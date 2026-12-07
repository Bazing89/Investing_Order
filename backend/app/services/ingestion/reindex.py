"""Process again every document that isn't indexed with the configured embedding model, such as
after the model changes. Chat search skips those documents until then. Then builds the RAPTOR
trees of personas that have none yet, or whose sources were just redone.

    uv run python -m app.services.ingestion.reindex
"""

import asyncio
import sys
from collections import Counter

from langchain_core.embeddings import Embeddings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.models import Document
from app.services import raptor
from app.services.ingestion.pipeline import ingest_document


async def reindex(
    settings: Settings | None = None,
    sessions: async_sessionmaker[AsyncSession] | None = None,
    embeddings: Embeddings | None = None,
) -> Counter[str]:
    """Returns how many documents ended up indexed, failed, and so on."""
    settings = settings or get_settings()
    sessions = sessions or get_sessionmaker()
    async with sessions() as db:
        ids = list(
            await db.scalars(
                select(Document.id)
                .where(Document.embedding_model.is_distinct_from(settings.embed_model))
                .order_by(Document.id)
            )
        )
    # one at a time, so a big backlog doesn't hit the rate limit. each persona's tree is
    # rebuilt once at the end, not once per document
    results = Counter(
        [
            await ingest_document(i, settings=settings, sessions=sessions, embeddings=embeddings)
            for i in ids
        ]
    )
    await raptor.rebuild_stale(settings, sessions, embeddings, documents=ids)
    return results


if __name__ == "__main__":
    # psycopg's async mode can't use Windows' default event loop
    loop = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    print(dict(asyncio.run(reindex(), loop_factory=loop)))
