import uuid
from collections.abc import Iterable
from typing import Annotated

import jwt
from fastapi import BackgroundTasks, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langchain_core.embeddings import Embeddings
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.security import decode_access_token
from app.core.session import get_db, get_sessionmaker
from app.models import User
from app.services import raptor
from app.services.accounts import is_closed
from app.services.roles import is_admin

# reads the token from "Authorization: Bearer <token>"
# auto_error is off so we can return our own 401
bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized from None

    user = await db.get(User, user_id)  # db.get sends a query to Postgres, so await is needed
    if user is None:
        raise unauthorized
    if is_closed(user):  # they left the company: a token from before stops working too
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This account is closed",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


# add current_user: CurrentUser to a route to make it login only
CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_admin(current_user: CurrentUser) -> User:
    if not is_admin(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admins can do that")
    return current_user


# add admin: AdminUser to a route to make it admins only (403 for everyone else)
AdminUser = Annotated[User, Depends(get_admin)]


# the embedding model uploads, transcripts and RAPTOR trees are processed with. None lets the
# pipeline use the configured Azure OpenAI model; a dependency so tests can swap in a fake one
# and never call the api
def get_embeddings() -> Embeddings | None:
    return None


# rebuilds personas' RAPTOR trees after the response (raptor.rebuild_later). add
# rebuild_trees: RebuildTrees to a route, then call rebuild_trees([persona ids]) after commit
class TreeRebuilds:
    def __init__(
        self,
        background_tasks: BackgroundTasks,
        settings: Annotated[Settings, Depends(get_settings)],
        sessions: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
        embeddings: Annotated[Embeddings | None, Depends(get_embeddings)],
    ) -> None:
        self.background_tasks = background_tasks
        self.args = (settings, sessions, embeddings)

    def __call__(self, persona_ids: Iterable[int]) -> None:
        raptor.rebuild_later(self.background_tasks, persona_ids, *self.args)


RebuildTrees = Annotated[TreeRebuilds, Depends()]
