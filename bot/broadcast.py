"""Rate-limited broadcast sender.

Telegram allows ~30 messages/sec to different users; we stay well under with a
small per-message delay and an asyncio loop. Each recipient gets the post
rendered with a buy button in their own language. Failures are counted, never
fatal, and the run is recorded in the broadcasts table.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter

from db.models import Post
from services import record_broadcast, resolve_recipients

from .keyboards import buy_button_markup
from .locales import DEFAULT_LANG

logger = logging.getLogger("sarvi.broadcast")

# ~20 msg/sec — comfortably below Telegram's global limit.
DEFAULT_DELAY = 0.05


@dataclass
class BroadcastResult:
    total: int
    sent: int
    failed: int
    broadcast_id: int


async def _send_one(bot: Bot, chat_id: int, post: Post, lang: str) -> None:
    text = post.text or ""
    kb = buy_button_markup(post, lang)

    if post.media_type == "text":
        await bot.send_message(chat_id, text or "—", reply_markup=kb)
    elif post.media_type == "photo":
        await bot.send_photo(chat_id, post.file_id, caption=text or None, reply_markup=kb)
    elif post.media_type == "voice":
        await bot.send_voice(chat_id, post.file_id, caption=text or None, reply_markup=kb)
    elif post.media_type == "video":
        await bot.send_video(chat_id, post.file_id, caption=text or None, reply_markup=kb)
    elif post.media_type == "video_note":
        # video_note supports neither caption nor inline keyboard.
        await bot.send_video_note(chat_id, post.file_id)
        if text or kb:
            await bot.send_message(chat_id, text or "—", reply_markup=kb)
    else:
        await bot.send_message(chat_id, text or "—", reply_markup=kb)


async def run_broadcast(
    bot: Bot,
    post: Post,
    segment: str,
    *,
    delay: float = DEFAULT_DELAY,
) -> BroadcastResult:
    recipients = await resolve_recipients(segment, post.language)
    sent = 0
    failed = 0

    for customer in recipients:
        lang = customer.language or DEFAULT_LANG
        try:
            await _send_one(bot, customer.telegram_id, post, lang)
            sent += 1
        except TelegramRetryAfter as e:
            # honour Telegram's backoff, then retry once
            await asyncio.sleep(e.retry_after)
            try:
                await _send_one(bot, customer.telegram_id, post, lang)
                sent += 1
            except Exception:  # noqa: BLE001
                failed += 1
        except Exception as e:  # noqa: BLE001  (blocked, deactivated, etc.)
            failed += 1
            logger.info("broadcast send failed for %s: %s", customer.telegram_id, e)
        await asyncio.sleep(delay)

    broadcast = await record_broadcast(
        post_id=post.id,
        segment=segment,
        language=post.language,
        sent_count=sent,
        failed_count=failed,
    )
    return BroadcastResult(
        total=len(recipients), sent=sent, failed=failed, broadcast_id=broadcast.id
    )
