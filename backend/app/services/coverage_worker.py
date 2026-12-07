"""Run with: uv run python -m app.services.coverage_worker."""

import asyncio
import logging
import sys

from app.core.config import get_settings
from app.core.session import get_sessionmaker
from app.services import coverage_jobs

LOG = logging.getLogger(__name__)


async def run():
    settings, sessions = get_settings(), get_sessionmaker()
    while True:
        try:
            job = await coverage_jobs.claim(sessions, settings)
            if job:
                await coverage_jobs.perform(sessions, settings, job)
                continue
        except Exception as error:
            LOG.warning("Coverage worker unavailable: %s", type(error).__name__)
        await asyncio.sleep(2)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    loop = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    asyncio.run(run(), loop_factory=loop)
