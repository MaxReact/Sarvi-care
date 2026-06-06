"""Lokal jonli demo — Phase 2 admin oqimi (Telegramsiz).

Haqiqiy handlerlar + haqiqiy baza orqali: passport qo'shish, /neworder,
limit oshishi ogohlantirishi, /limit, /pending, /sold, /cancelorder.

Ishlatish:
    python -m scripts.demo_orders
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from bot.handlers import orders as oh
from bot.handlers import passports as ph
from db import init_db

ADMIN = 100


def _kb(markup) -> str:
    if markup is None:
        return ""
    rows = getattr(markup, "inline_keyboard", None) or getattr(markup, "keyboard", None)
    if not rows:
        return ""
    return "  [tugmalar: " + " | ".join(b.text for r in rows for b in r) + "]"


class Out:
    async def answer(self, text, reply_markup=None):
        print(f"  🤖 {text}{_kb(reply_markup)}")

    async def edit_text(self, text, reply_markup=None):
        print(f"  🤖 {text}{_kb(reply_markup)}")

    async def edit_reply_markup(self, reply_markup=None):
        pass


OUT = Out()


def M(text=None):
    return SimpleNamespace(
        text=text, from_user=SimpleNamespace(id=ADMIN, username="admin"),
        answer=OUT.answer,
    )


def C(data):
    async def _ans(*a, **k):
        return None
    return SimpleNamespace(
        data=data, from_user=SimpleNamespace(id=ADMIN, username="admin"),
        message=OUT, answer=_ans,
    )


def Cmd(args):
    return SimpleNamespace(args=args)


def state():
    return FSMContext(MemoryStorage(), StorageKey(bot_id=1, chat_id=ADMIN, user_id=ADMIN))


def who(text):
    print(f"  👮 ADMIN: {text}")


def hr(title):
    print("\n" + "=" * 64 + f"\n{title}\n" + "=" * 64)


async def main():
    await init_db()
    st = state()

    hr("1) Passport qo'shish — /addpassport")
    who("/addpassport"); await ph.cmd_addpassport(M(), st)
    who("Sarvi Ahmedova"); await ph.addpassport_name(M("Sarvi Ahmedova"), st)
    who("AA1234567"); await ph.addpassport_number(M("AA1234567"), st)
    who("-  (standart limit)"); await ph.addpassport_limit(M("-"), st)

    hr("2) Yangi buyurtma — /neworder (limit ichida)")
    who("/neworder"); await oh.cmd_neworder(M(), st)
    who("998901234567"); await oh.neworder_phone(M("998901234567"), st)
    who("Akmal Karimov"); await oh.neworder_new_customer(M("Akmal Karimov"), st)
    who("[Ozon]"); await oh.neworder_platform(C("ord:platform:ozon"), st)
    who("[Passport #1]"); await oh.neworder_passport(C("ord:passport:1"), st)
    who("Lab pomada"); await oh.neworder_item_name(M("Lab pomada"), st)
    who("3"); await oh.neworder_item_qty(M("3"), st)
    who("150000"); await oh.neworder_item_cost(M("150000"), st)
    who("[Tugatish]"); await oh.neworder_item_done(C("ord:item:done"), st)

    hr("3) Limit holatini ko'rish — /limit 1")
    who("/limit 1"); await ph.cmd_limit(M(), Cmd("1"))

    hr("4) Limitdan oshib ketadigan buyurtma (OGOHLANTIRISH)")
    who("/neworder"); await oh.cmd_neworder(M(), st)
    who("998901234567"); await oh.neworder_phone(M("998901234567"), st)
    who("[Yandex]"); await oh.neworder_platform(C("ord:platform:yandex"), st)
    who("[Passport #1]"); await oh.neworder_passport(C("ord:passport:1"), st)
    who("Parfyum"); await oh.neworder_item_name(M("Parfyum"), st)
    who("1"); await oh.neworder_item_qty(M("1"), st)
    who("2500000"); await oh.neworder_item_cost(M("2500000"), st)
    who("[Tugatish]"); await oh.neworder_item_done(C("ord:item:done"), st)

    hr("5) Sotuv kutilayotgan buyurtmalar — /pending")
    who("/pending"); await oh.cmd_pending(M())

    hr("6) Sotildi — /sold 1 (umumiy summa)")
    who("/sold 1"); await oh.cmd_sold(M(), Cmd("1"), st)
    who("[Umumiy summa]"); await oh.sold_mode_total(C("sold:total"), st)
    who("750000"); await oh.sold_total(M("750000"), st)

    hr("7) Buyurtmani bekor qilish — /cancelorder 2 (limit tiklanadi)")
    who("/cancelorder 2"); await oh.cmd_cancelorder(M(), Cmd("2"))

    hr("8) Yakuniy limit — /limit 1")
    who("/limit 1"); await ph.cmd_limit(M(), Cmd("1"))


if __name__ == "__main__":
    asyncio.run(main())
