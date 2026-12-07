from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text

from app.api.deps import DbSession
from app.core.config import Settings, get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
    }


@router.get("/health/db")
async def health_db(db: DbSession) -> dict[str, str | None]:
    result = await db.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
    return {"status": "ok", "database": "postgresql", "pgvector": result.scalar_one_or_none()}
