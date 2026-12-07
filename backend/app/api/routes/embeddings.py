import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import AdminUser, DbSession
from app.core.config import Settings, get_settings
from app.core.session import get_sessionmaker
from app.schemas import EmbeddingMap
from app.services.EmbeddingMap import projection

router = APIRouter(prefix="/embeddings", tags=["embeddings"])
LOG = logging.getLogger(__name__)

# how often the stream sends the latest progress while the layout is computed
TICK_SECONDS = 0.25

GroupByQuery = Annotated[projection.GroupBy, Query(description="colour by employee or persona")]


# every searchable chunk as a point in 3D, coloured by employee or persona
@router.get("/3d", response_model=EmbeddingMap)
async def embedding_map_3d(
    current_user: AdminUser,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    group_by: GroupByQuery = "employee",
) -> EmbeddingMap:
    result = await projection.embedding_map(db, current_user, settings, group_by)
    return EmbeddingMap.model_validate(result)


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"


# the same map as /3d, streamed as server-sent events so the page can show a progress bar:
# {"type": "progress", "stage", "progress"} while it works, then one "result" or "error"
@router.get("/3d/stream")
async def embedding_map_3d_stream(
    current_user: AdminUser,
    sessions: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
    settings: Annotated[Settings, Depends(get_settings)],
    group_by: GroupByQuery = "employee",
) -> StreamingResponse:
    latest = {"stage": "starting", "progress": 0.0}

    # called from the umap thread as well: only swap in the newest value
    def report(stage: str, fraction: float) -> None:
        latest.update(stage=stage, progress=fraction)

    # the request session is closed once streaming starts, so the work opens its own
    async def compute() -> projection.Projection:
        async with sessions() as db:
            return await projection.embedding_map(db, current_user, settings, group_by, report)

    async def events() -> AsyncIterator[str]:
        task = asyncio.create_task(compute())
        sent = None
        try:
            while True:
                snapshot = (latest["stage"], round(latest["progress"], 3))
                if snapshot != sent:
                    sent = snapshot
                    yield _sse({"type": "progress", "stage": sent[0], "progress": sent[1]})
                if task.done():
                    break
                await asyncio.wait({task}, timeout=TICK_SECONDS)
            try:
                result = task.result()
            except Exception:
                LOG.exception("embedding map failed")
                yield _sse({"type": "error", "message": "Could not compute the embedding map."})
                return
            body = EmbeddingMap.model_validate(result).model_dump(mode="json")
            yield _sse({"type": "result", "map": body})
        finally:
            # the client left: stop the work. a thread already running umap still finishes
            if not task.done():
                task.cancel()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
