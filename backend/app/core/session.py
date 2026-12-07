from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

settings = get_settings()


# every model inherits from this
class Base(DeclarativeBase):
    pass


# pool_pre_ping checks a pooled connection is still alive before using it,
# so a db restart doesn't turn the next request into a 500
engine = create_async_engine(settings.sqlalchemy_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, autoflush=False, expire_on_commit=False)


# each request gets its own session, always closed after
async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as db:
        yield db


# for work that outlives the request's session, like saving a chat after its reply has
# streamed. a dependency so tests can point it at the test database
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    return SessionLocal
