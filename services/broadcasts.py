"""Broadcast segments + recording. Sending itself lives in bot/broadcast.py."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import List, Optional

from sqlalchemy import select

from db import async_session
from db.models import Broadcast, Customer

SEGMENTS = ("all", "last_30", "oldest_200", "uz", "ru")

SEGMENT_LABELS = {
    "all": "Hammaga",
    "last_30": "Oxirgi 30 kun",
    "oldest_200": "Eng eski 200",
    "uz": "Faqat uz",
    "ru": "Faqat ru",
}


async def resolve_recipients(
    segment: str, post_language: str = "both"
) -> List[Customer]:
    """Return customers matching the segment, restricted to real Telegram users.

    Synthetic admin-created customers (telegram_id <= 0) are excluded — they
    have no real chat. A post limited to one language (uz/ru) further narrows
    the audience to that language.
    """
    async with async_session() as session:
        stmt = select(Customer).where(Customer.telegram_id > 0)

        if segment == "last_30":
            since = datetime.now() - timedelta(days=30)
            stmt = stmt.where(Customer.created_at >= since)
        elif segment == "uz":
            stmt = stmt.where(Customer.language == "uz")
        elif segment == "ru":
            stmt = stmt.where(Customer.language == "ru")

        if post_language in ("uz", "ru"):
            stmt = stmt.where(Customer.language == post_language)

        if segment == "oldest_200":
            stmt = stmt.order_by(Customer.created_at.asc()).limit(200)
        else:
            stmt = stmt.order_by(Customer.created_at.asc())

        return list((await session.execute(stmt)).scalars().all())


async def record_broadcast(
    *,
    post_id: int,
    segment: str,
    language: str,
    sent_count: int,
    failed_count: int,
) -> Broadcast:
    async with async_session() as session:
        broadcast = Broadcast(
            post_id=post_id,
            segment=segment,
            language=language,
            sent_count=sent_count,
            failed_count=failed_count,
        )
        session.add(broadcast)
        await session.commit()
        await session.refresh(broadcast)
        return broadcast
