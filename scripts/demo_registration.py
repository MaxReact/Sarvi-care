"""Lokal jonli demo — Telegramsiz ro'yxatdan o'tish oqimini ko'rsatadi.

Haqiqiy handlerlar + haqiqiy SQLite bazasi (DATABASE_URL) ishlatiladi.
Telegram transporti o'rniga Message/CallbackQuery soxta (mock) qilinadi,
botning har bir javobi transkript sifatida chop etiladi.

Ishlatish:
    python -m scripts.demo_registration
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from bot.handlers import registration as reg
from db import async_session, init_db
from db.models import Customer
from sqlalchemy import select


def _fmt_markup(markup) -> str:
    if markup is None:
        return ""
    rows = getattr(markup, "inline_keyboard", None) or getattr(
        markup, "keyboard", None
    )
    if not rows:
        return "  [klaviatura olib tashlandi]"
    labels = [btn.text for row in rows for btn in row]
    return "  [tugmalar: " + " | ".join(labels) + "]"


class FakeMessage:
    """message.answer ni yozib oluvchi soxta xabar."""

    def __init__(self, user_id, username, text=None, contact_phone=None):
        self.text = text
        self.contact = (
            SimpleNamespace(phone_number=contact_phone) if contact_phone else None
        )
        self.from_user = SimpleNamespace(id=user_id, username=username)

    async def answer(self, text, reply_markup=None):
        print(f"  🤖 BOT: {text}{_fmt_markup(reply_markup)}")


class FakeCallbackMessage:
    async def edit_text(self, text, reply_markup=None):
        print(f"  🤖 BOT: {text}{_fmt_markup(reply_markup)}")

    async def answer(self, text, reply_markup=None):
        print(f"  🤖 BOT: {text}{_fmt_markup(reply_markup)}")


class FakeCallback:
    def __init__(self, user_id, username, data):
        self.data = data
        self.from_user = SimpleNamespace(id=user_id, username=username)
        self.message = FakeCallbackMessage()

    async def answer(self, *args, **kwargs):
        pass


def new_state(user_id) -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=user_id, user_id=user_id)
    return FSMContext(storage=storage, key=key)


def user_says(text):
    print(f"  👤 MIJOZ: {text}")


async def register_new_customer(user_id, username, lang, phone, name, region, address, instagram):
    print("\n" + "=" * 64)
    print(f"SSENARIY: yangi mijoz @{username} ({lang})")
    print("=" * 64)
    state = new_state(user_id)

    user_says("/start")
    await reg.cmd_start(FakeMessage(user_id, username), state)

    user_says(f"[til tugmasi: {lang}]")
    await reg.on_language(FakeCallback(user_id, username, f"lang:{lang}"), state)

    user_says(f"[kontakt ulashildi: {phone}]")
    await reg.on_contact(
        FakeMessage(user_id, username, contact_phone=phone), state
    )

    user_says(name)
    await reg.on_full_name(FakeMessage(user_id, username, text=name), state)

    user_says(region)
    await reg.on_region(FakeMessage(user_id, username, text=region), state)

    user_says(address)
    await reg.on_address(FakeMessage(user_id, username, text=address), state)

    user_says(instagram)
    await reg.on_instagram(FakeMessage(user_id, username, text=instagram), state)


async def returning_customer(user_id, username, lang, phone):
    print("\n" + "=" * 64)
    print(f"SSENARIY: qaytgan mijoz @{username} (o'sha telefon: {phone})")
    print("=" * 64)
    state = new_state(user_id)
    user_says("/start")
    await reg.cmd_start(FakeMessage(user_id, username), state)
    user_says(f"[til tugmasi: {lang}]")
    await reg.on_language(FakeCallback(user_id, username, f"lang:{lang}"), state)
    user_says(f"[kontakt ulashildi: {phone}]")
    await reg.on_contact(FakeMessage(user_id, username, contact_phone=phone), state)


async def dump_db():
    print("\n" + "=" * 64)
    print("BAZADAGI MIJOZLAR (customers jadvali)")
    print("=" * 64)
    async with async_session() as session:
        rows = (await session.execute(select(Customer))).scalars().all()
        for c in rows:
            print(
                f"  tg_id={c.telegram_id} | {c.phone} | {c.full_name!r} | "
                f"{c.region} | lang={c.language} | ig={c.instagram} | "
                f"@{c.telegram_username}"
            )
        print(f"  Jami: {len(rows)} ta mijoz")


async def main():
    await init_db()
    # 1) o'zbek tilida yangi mijoz (telefon xom formatda kiritiladi)
    await register_new_customer(
        user_id=1001, username="ali_dev", lang="uz",
        phone="+998 90 123 45 67", name="Ali Valiyev",
        region="Toshkent", address="Chilonzor 5-kvartal, 12-uy",
        instagram="ali_cosmetics",
    )
    # 2) rus tilida yangi mijoz (instagramni o'tkazib yuboradi)
    await register_new_customer(
        user_id=1002, username="dilnoza_ru", lang="ru",
        phone="998901112233", name="Dilnoza Karimova",
        region="Samarqand", address="Registon ko'chasi 1",
        instagram="⏭ Пропустить",
    )
    # 3) birinchi mijoz qaytib keladi (qayta so'ralmaydi)
    await returning_customer(
        user_id=1001, username="ali_dev", lang="ru",
        phone="998901234567",
    )
    await dump_db()


if __name__ == "__main__":
    asyncio.run(main())
