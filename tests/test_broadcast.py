"""Tests for posts, broadcast segments, and the rate-limited sender."""
from datetime import datetime, timedelta

import pytest

from bot.broadcast import run_broadcast
from db import async_session
from db.models import Customer, Post
from services import (
    create_post,
    find_or_create_for_order,
    get_post,
    list_posts,
    resolve_recipients,
    upsert_customer,
)

pytestmark = pytest.mark.asyncio


async def _customer(tid, phone, lang="uz", name="C", created_at=None):
    await upsert_customer(
        telegram_id=tid, phone=phone, language=lang, full_name=name
    )
    if created_at is not None:
        async with async_session() as s:
            c = await s.get(Customer, tid)
            c.created_at = created_at
            await s.commit()


# ----------------------------------------------------------------------------
# posts
# ----------------------------------------------------------------------------
async def test_create_and_list_posts():
    p = await create_post(
        media_type="text", text="Salom", has_buy_button=True,
        buy_button_text="Buyurtma", language="uz",
    )
    assert p.id is not None
    got = await get_post(p.id)
    assert got.text == "Salom" and got.has_buy_button is True
    assert len(await list_posts()) == 1


# ----------------------------------------------------------------------------
# segments
# ----------------------------------------------------------------------------
async def test_segment_all_excludes_synthetic():
    await _customer(1, "998900000001", lang="uz")
    await _customer(2, "998900000002", lang="ru")
    # admin-created (synthetic negative id) must be excluded
    await find_or_create_for_order(phone="998900000099", full_name="Walk-in")

    recipients = await resolve_recipients("all", "both")
    ids = {c.telegram_id for c in recipients}
    assert ids == {1, 2}


async def test_segment_language_filter():
    await _customer(1, "998900000001", lang="uz")
    await _customer(2, "998900000002", lang="ru")
    uz = await resolve_recipients("uz", "both")
    ru = await resolve_recipients("ru", "both")
    assert {c.telegram_id for c in uz} == {1}
    assert {c.telegram_id for c in ru} == {2}


async def test_post_language_narrows_audience():
    await _customer(1, "998900000001", lang="uz")
    await _customer(2, "998900000002", lang="ru")
    # segment 'all' but a uz-only post -> only uz recipients
    recipients = await resolve_recipients("all", "uz")
    assert {c.telegram_id for c in recipients} == {1}


async def test_segment_last_30_excludes_old():
    await _customer(1, "998900000001", created_at=datetime.now())
    await _customer(
        2, "998900000002", created_at=datetime.now() - timedelta(days=60)
    )
    recipients = await resolve_recipients("last_30", "both")
    assert {c.telegram_id for c in recipients} == {1}


# ----------------------------------------------------------------------------
# sender
# ----------------------------------------------------------------------------
class FakeBot:
    """Records send calls; raises for a chosen chat_id to simulate a block."""

    def __init__(self, fail_chat_id=None):
        self.calls = []
        self.fail_chat_id = fail_chat_id

    async def _record(self, method, chat_id, **kwargs):
        if chat_id == self.fail_chat_id:
            raise RuntimeError("bot was blocked by the user")
        self.calls.append((method, chat_id, kwargs))

    async def send_message(self, chat_id, text, reply_markup=None):
        await self._record("message", chat_id, text=text, reply_markup=reply_markup)

    async def send_photo(self, chat_id, file_id, caption=None, reply_markup=None):
        await self._record("photo", chat_id, file_id=file_id, reply_markup=reply_markup)

    async def send_voice(self, chat_id, file_id, caption=None, reply_markup=None):
        await self._record("voice", chat_id, file_id=file_id)

    async def send_video(self, chat_id, file_id, caption=None, reply_markup=None):
        await self._record("video", chat_id, file_id=file_id)

    async def send_video_note(self, chat_id, file_id):
        await self._record("video_note", chat_id, file_id=file_id)


async def test_run_broadcast_counts_sent_and_failed():
    await _customer(1, "998900000001", lang="uz")
    await _customer(2, "998900000002", lang="ru")
    await _customer(3, "998900000003", lang="uz")
    post = await create_post(media_type="text", text="Aksiya!", language="both")

    bot = FakeBot(fail_chat_id=2)  # user 2 blocked the bot
    result = await run_broadcast(bot, post, "all", delay=0)

    assert result.total == 3
    assert result.sent == 2
    assert result.failed == 1
    # two successful send_message calls recorded
    assert len([c for c in bot.calls if c[0] == "message"]) == 2


async def test_run_broadcast_attaches_buy_button():
    await _customer(1, "998900000001", lang="uz")
    post = await create_post(
        media_type="photo", file_id="FILEID123", text="Look",
        has_buy_button=True, language="both",
    )
    bot = FakeBot()
    result = await run_broadcast(bot, post, "all", delay=0)

    assert result.sent == 1
    method, chat_id, kwargs = bot.calls[0]
    assert method == "photo" and kwargs["file_id"] == "FILEID123"
    # buy button rendered for the recipient
    assert kwargs["reply_markup"] is not None
    assert kwargs["reply_markup"].inline_keyboard[0][0].url.startswith("https://t.me/")


async def test_run_broadcast_records_row():
    await _customer(1, "998900000001", lang="uz")
    post = await create_post(media_type="text", text="x", language="both")
    bot = FakeBot()
    result = await run_broadcast(bot, post, "all", delay=0)

    from db.models import Broadcast

    async with async_session() as s:
        bc = await s.get(Broadcast, result.broadcast_id)
        assert bc is not None
        assert bc.post_id == post.id
        assert bc.sent_count == 1
        assert bc.segment == "all"
