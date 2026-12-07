import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChatProject


async def own_project(db: AsyncSession, user_id: uuid.UUID, project_id: uuid.UUID) -> ChatProject:
    # Keep deletion from racing a validated assignment in this transaction.
    project = await db.scalar(
        select(ChatProject)
        .where(ChatProject.id == project_id, ChatProject.user_id == user_id)
        .with_for_update()
    )
    if project is None:
        raise HTTPException(404, "Project not found")
    return project
