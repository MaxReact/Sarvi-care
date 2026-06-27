"""Post persistence (broadcast content). Only Telegram file_id is stored."""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy import select

from db import async_session
from db.models import Post

MEDIA_TYPES = ("photo", "voice", "video", "video_note", "text")


async def create_post(
    *,
    media_type: str,
    file_id: Optional[str] = None,
    text: Optional[str] = None,
    has_buy_button: bool = False,
    buy_button_text: Optional[str] = None,
    language: str = "both",
    created_by: Optional[int] = None,
) -> Post:
    async with async_session() as session:
        post = Post(
            media_type=media_type,
            file_id=file_id,
            text=text,
            has_buy_button=has_buy_button,
            buy_button_text=buy_button_text,
            language=language,
            created_by=created_by,
        )
        session.add(post)
        await session.commit()
        await session.refresh(post)
        return post


async def get_post(post_id: int) -> Optional[Post]:
    async with async_session() as session:
        return await session.get(Post, post_id)


async def list_posts(limit: int = 20) -> List[Post]:
    async with async_session() as session:
        stmt = select(Post).order_by(Post.id.desc()).limit(limit)
        return list((await session.execute(stmt)).scalars().all())
