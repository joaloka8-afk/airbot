"""Run on startup to create tables if they don't exist."""
from .database import engine, Base
from . import models  # noqa: F401 — side-effect import registers all models


async def run_migrations():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
