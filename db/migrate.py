"""Standalone migration runner: creates all tables (MVP).

Usage:
    python -m db.migrate
"""
from __future__ import annotations

import asyncio

from .database import init_db


async def _run() -> None:
    await init_db()
    print("✅ All tables created.")


if __name__ == "__main__":
    asyncio.run(_run())
