"""Run on startup to create tables if they don't exist."""
import asyncio
import logging
from .database import engine, Base
from . import models  # noqa: F401 — side-effect import registers all models

log = logging.getLogger(__name__)


async def run_migrations(retries: int = 10, delay: float = 3.0):
    for attempt in range(1, retries + 1):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            log.info("DB migrations complete")
            return
        except Exception as e:
            if attempt == retries:
                raise
            log.warning("DB not ready (attempt %d/%d): %s — retrying in %.0fs", attempt, retries, e, delay)
            await asyncio.sleep(delay)
