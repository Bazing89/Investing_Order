from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, DbSession
from app.core.config import Settings, get_settings
from app.schemas.knowledge_assessment import AssessmentRequest, AssessmentState
from app.services import coverage_jobs

router = APIRouter(prefix="/knowledge-assessments", tags=["knowledge coverage"])
Config = Annotated[Settings, Depends(get_settings)]


# POST allows the same collection scope on both endpoints; focus is server-defined.
# Current returns saved progress and repairs missing jobs; it never calls the model.
@router.post("/current", response_model=AssessmentState)
async def current(body: AssessmentRequest, user: CurrentUser, db: DbSession, settings: Config):
    state = await coverage_jobs.ensure(db, user, body, settings, viewing=True)
    await db.commit()
    return state


@router.post("/retry", response_model=AssessmentState)
async def retry(body: AssessmentRequest, user: CurrentUser, db: DbSession, settings: Config):
    state = await coverage_jobs.ensure(db, user, body, settings, retry=True, viewing=True)
    await db.commit()
    return state


@router.post("/check", response_model=AssessmentState, status_code=202, deprecated=True)
async def check(body: AssessmentRequest, user: CurrentUser, db: DbSession, settings: Config):
    return await current(body, user, db, settings)
