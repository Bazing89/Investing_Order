import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Response
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.models import ChatProject
from app.schemas.schemas import ProjectName, ProjectRead
from app.services.ChatStorage.projects import own_project

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectRead])
async def list_projects(current_user: CurrentUser, db: DbSession) -> Sequence[ChatProject]:
    return (
        await db.scalars(
            select(ChatProject)
            .where(ChatProject.user_id == current_user.user_id)
            .order_by(ChatProject.name, ChatProject.id)
        )
    ).all()


@router.post("", response_model=ProjectRead, status_code=201)
async def create_project(
    body: ProjectName, current_user: CurrentUser, db: DbSession
) -> ChatProject:
    project = ChatProject(user_id=current_user.user_id, name=body.name)
    db.add(project)
    await db.commit()
    return project


@router.patch("/{project_id}", response_model=ProjectRead)
async def rename_project(
    project_id: uuid.UUID, body: ProjectName, current_user: CurrentUser, db: DbSession
) -> ChatProject:
    project = await own_project(db, current_user.user_id, project_id)
    project.name = body.name
    await db.commit()
    return project


@router.delete("/{project_id}", status_code=204)
async def delete_project(
    project_id: uuid.UUID, current_user: CurrentUser, db: DbSession
) -> Response:
    await db.delete(await own_project(db, current_user.user_id, project_id))
    await db.commit()
    return Response(status_code=204)
