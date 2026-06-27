"""Lokal jonli demo — Phase 3 post + rassilka (Telegramsiz).

Soxta Bot orqali har bir "yuborish"ni chop etadi: segment, buy-button URL,
rate limit hisobi, sent/failed.

Ishlatish:
    python -m scripts.demo_broadcast
"""
from __future__ import annotations

import asyncio

from bot.broadcast import run_broadcast
from services import create_post, resolve_recipients, upsert_customer
from db import init_db


class FakeBot:
    """Telegram o'rniga — yuborilgan xabarlarni chop etadi. user 333 bloklagan."""

    async def _show(self, kind, chat_id, text=None, markup=None):
        if chat_id == 333:
            raise RuntimeError("user blocked the bot")
        line = f"  📨 → {chat_id} [{kind}]"
        if text:
            line += f" «{text}»"
        if markup is not None:
            btn = markup.inline_keyboard[0][0]
            line += f"  🛍[{btn.text} → {btn.url}]"
        print(line)

    async def send_message(self, chat_id, text, reply_markup=None):
        await self._show("text", chat_id, text, reply_markup)

    async def send_photo(self, chat_id, file_id, caption=None, reply_markup=None):
        await self._show("photo", chat_id, caption, reply_markup)

    async def send_voice(self, chat_id, file_id, caption=None, reply_markup=None):
        await self._show("voice", chat_id, caption, reply_markup)

    async def send_video(self, chat_id, file_id, caption=None, reply_markup=None):
        await self._show("video", chat_id, caption, reply_markup)

    async def send_video_note(self, chat_id, file_id):
        await self._show("video_note", chat_id)


def hr(title):
    print("\n" + "=" * 64 + f"\n{title}\n" + "=" * 64)


async def main():
    await init_db()

    hr("1) Mijozlar (ro'yxatdan o'tgan)")
    await upsert_customer(telegram_id=111, phone="998900000001", language="uz", full_name="Akmal")
    await upsert_customer(telegram_id=222, phone="998900000002", language="ru", full_name="Olga")
    await upsert_customer(telegram_id=333, phone="998900000003", language="uz", full_name="Dilnoza")
    print("  111 Akmal (uz), 222 Olga (ru), 333 Dilnoza (uz, botni bloklagan)")

    hr("2) Post yaratish (rasm + matn + buy button, til=both)")
    post = await create_post(
        media_type="photo", file_id="AgACAgIx...", text="Yangi kollektsiya! 💄",
        has_buy_button=True, language="both",
    )
    print(f"  Post #{post.id} saqlandi (faqat file_id, fayl emas)")

    hr("3) Rassilka — segment: Hammaga")
    recipients = await resolve_recipients("all", post.language)
    print(f"  Qabul qiluvchilar: {len(recipients)} ta (sintetik mijozlar chiqarib tashlanadi)\n")
    result = await run_broadcast(FakeBot(), post, "all", delay=0)
    print(
        f"\n  ✅ Yuborildi: {result.sent} · ❌ Xato: {result.failed} · "
        f"Jami: {result.total} · broadcast #{result.broadcast_id}"
    )

    hr("4) Til-segment: Faqat ru")
    result_ru = await run_broadcast(FakeBot(), post, "ru", delay=0)
    print(f"\n  ru-mijozlarga: yuborildi {result_ru.sent}")


if __name__ == "__main__":
    asyncio.run(main())
