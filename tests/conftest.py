"""Pytest configuration: isolated test environment + fresh DB per test.

Env vars are set BEFORE importing project modules, because ``config.settings``
and the SQLAlchemy engine are built at import time from the environment.
"""
from __future__ import annotations

import os
import tempfile

# --- must run before any project import ---
_TMP_DB = os.path.join(tempfile.gettempdir(), "sarvi_test.db")
os.environ.setdefault("BOT_TOKEN", "test-token")
os.environ.setdefault("ADMIN_IDS", "100,200")
os.environ.setdefault("OWNER_USERNAME", "sarvi_owner")
os.environ.setdefault("LIMIT_MODE", "calendar_month")
os.environ.setdefault("DEFAULT_PASSPORT_LIMIT_UZS", "2400000")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TMP_DB}"

import pytest_asyncio  # noqa: E402

from db.database import Base, engine  # noqa: E402


@pytest_asyncio.fixture(autouse=True)
async def fresh_db():
    """Drop & recreate all tables before each test for full isolation."""
    import db.models  # noqa: F401  (register mappers)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
