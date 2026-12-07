"""Resolve the user's upload collection and bind it to their interview atomically."""

from fastapi import HTTPException
from sqlalchemy import select

from app.models import Interview, User
from app.models.models import ContributionCollection


async def collection_for(db, user, interview_id=None, *, create=False, resume=False):
    if create:
        await db.execute(select(User.user_id).where(User.user_id == user.user_id).with_for_update())
    if resume and interview_id is None:
        # A draft upload in another tab may finish after the interview starts.
        interview_id = await db.scalar(select(Interview.interview_id).where(
            Interview.user_id == user.user_id, Interview.confirmed_at.is_(None)
        ).order_by(Interview.created_at.desc()).limit(1))
    condition = (ContributionCollection.interview_id == interview_id if interview_id
                 else ContributionCollection.interview_id.is_(None))
    query = select(ContributionCollection).where(
        ContributionCollection.user_id == user.user_id, condition
    ).execution_options(populate_existing=True)
    if create:
        query = query.with_for_update()
    collection = await db.scalar(query)
    if collection is None and interview_id:
        interview = await db.get(Interview, interview_id)
        if interview is None or interview.user_id != user.user_id:
            raise HTTPException(404, "Interview not found")
    if collection is None and create:
        collection = ContributionCollection(user_id=user.user_id, interview_id=interview_id)
        db.add(collection)
        await db.flush()
    return collection
