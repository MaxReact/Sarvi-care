"""Handler-level test of the /neworder and /sold flows (mocked aiogram)."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from bot.handlers import orders as oh
from services import create_passport, get_order, passport_remaining

pytestmark = pytest.mark.asyncio

ADMIN_ID = 100  # matches ADMIN_IDS in conftest


class Recorder:
    """Collects every text the bot sends so tests can assert on it."""

    def __init__(self):
        self.sent: list[str] = []

    async def answer(self, text, reply_markup=None):
        self.sent.append(text)

    async def edit_text(self, text, reply_markup=None):
        self.sent.append(text)

    async def edit_reply_markup(self, reply_markup=None):
        pass

    @property
    def last(self):
        return self.sent[-1] if self.sent else ""


def make_state():
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=ADMIN_ID, user_id=ADMIN_ID)
    return FSMContext(storage=storage, key=key)


def msg(rec, text=None):
    m = SimpleNamespace()
    m.text = text
    m.from_user = SimpleNamespace(id=ADMIN_ID, username="admin")
    m.answer = rec.answer
    return m


def cb(rec, data):
    c = SimpleNamespace()
    c.data = data
    c.from_user = SimpleNamespace(id=ADMIN_ID, username="admin")
    c.message = rec
    c.answer = AsyncMock()
    return c


def cmd(args):
    return SimpleNamespace(args=args)


async def _run_neworder(rec, state, passport_id, items, phone="998905554433"):
    await oh.cmd_neworder(msg(rec), state)
    await oh.neworder_phone(msg(rec, phone), state)
    # new customer path
    await oh.neworder_new_customer(msg(rec, "Akmal"), state)
    await oh.neworder_platform(cb(rec, "ord:platform:ozon"), state)
    await oh.neworder_passport(cb(rec, f"ord:passport:{passport_id}"), state)
    for name, qty, cost in items:
        await oh.neworder_item_name(msg(rec, name), state)
        await oh.neworder_item_qty(msg(rec, str(qty)), state)
        await oh.neworder_item_cost(msg(rec, str(cost)), state)
        # stay in item_more; caller decides more/done
    await oh.neworder_item_done(cb(rec, "ord:item:done"), state)


async def test_neworder_creates_ordered_order():
    p = await create_passport("Holder", "AA1234567", limit_uzs=1_000_000)
    rec, state = Recorder(), make_state()

    await _run_neworder(
        rec, state, p.id,
        items=[("Lipstick", 2, 150_000), ("Cream", 1, 200_000)],
    )

    # flow finished
    assert await state.get_state() is None
    # exactly one order persisted, status ordered, total 500k
    order = await get_order(1)
    assert order is not None
    assert order.status == "ordered"
    assert order.total_cost_uzs == 500_000
    assert len(order.items) == 2
    assert "saqlandi" in rec.last
    # limit consumed
    assert await passport_remaining(p.id) == 500_000


async def test_neworder_warns_when_over_limit():
    p = await create_passport("Holder", "AA7654321", limit_uzs=100_000)
    rec, state = Recorder(), make_state()

    await _run_neworder(
        rec, state, p.id, items=[("Expensive", 1, 500_000)],
    )
    # order still saved, but warning shown
    order = await get_order(1)
    assert order is not None and order.status == "ordered"
    assert "OGOHLANTIRISH" in rec.last


async def test_sold_total_flow_marks_sold():
    p = await create_passport("Holder", "AA0001112", limit_uzs=1_000_000)
    rec, state = Recorder(), make_state()
    await _run_neworder(rec, state, p.id, items=[("X", 1, 200_000)])

    # /sold 1 -> choose total -> enter amount
    await oh.cmd_sold(msg(rec), cmd("1"), state)
    await oh.sold_mode_total(cb(rec, "sold:total"), state)
    await oh.sold_total(msg(rec, "300000"), state)

    order = await get_order(1)
    assert order.status == "sold"
    assert order.total_sale_uzs == 300_000
    assert "Foyda" in rec.last


async def test_cancelorder_marks_cancelled_and_restores_limit():
    p = await create_passport("Holder", "AA0002223", limit_uzs=1_000_000)
    rec, state = Recorder(), make_state()
    await _run_neworder(rec, state, p.id, items=[("X", 1, 400_000)])
    assert await passport_remaining(p.id) == 600_000

    await oh.cmd_cancelorder(msg(rec), cmd("1"))
    order = await get_order(1)
    assert order.status == "cancelled"
    assert await passport_remaining(p.id) == 1_000_000


async def test_sold_unknown_order():
    rec, state = Recorder(), make_state()
    await oh.cmd_sold(msg(rec), cmd("999"), state)
    assert "topilmadi" in rec.last
