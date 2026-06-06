"""Service-level tests: passport limit logic + order lifecycle."""
from datetime import datetime

import pytest

from db import async_session
from db.models import Order
from services import (
    cancel_order,
    create_order,
    create_passport,
    find_or_create_for_order,
    get_order,
    get_passport,
    mark_sold,
    passport_remaining,
    passport_used,
    pending_orders,
    set_limit,
)

pytestmark = pytest.mark.asyncio


async def _customer(phone="998901234567", name="Test"):
    customer, _ = await find_or_create_for_order(phone=phone, full_name=name)
    return customer


async def test_find_or_create_synthetic_id_and_reuse():
    c1, created1 = await find_or_create_for_order(phone="998901112233", full_name="A")
    assert created1 is True
    assert c1.telegram_id < 0  # synthetic, not a real telegram user
    c2, created2 = await find_or_create_for_order(phone="998901112233", full_name="B")
    assert created2 is False
    assert c2.telegram_id == c1.telegram_id  # same record, no duplicate


async def test_create_order_counts_toward_passport_used():
    cust = await _customer()
    p = await create_passport("Holder", "AA1111111", limit_uzs=1_000_000)

    order = await create_order(
        customer_id=cust.telegram_id,
        passport_id=p.id,
        platform="ozon",
        items=[
            {"product_name": "Lipstick", "qty": 2, "unit_cost_uzs": 150_000},
            {"product_name": "Cream", "qty": 1, "unit_cost_uzs": 200_000},
        ],
    )
    assert order.status == "ordered"
    assert order.total_cost_uzs == 500_000  # 2*150k + 200k

    assert await passport_used(p.id) == 500_000
    assert await passport_remaining(p.id) == 500_000


async def test_cancelled_order_restores_limit():
    cust = await _customer()
    p = await create_passport("Holder", "AA2222222", limit_uzs=1_000_000)
    order = await create_order(
        customer_id=cust.telegram_id,
        passport_id=p.id,
        platform="wb",
        items=[{"product_name": "X", "qty": 1, "unit_cost_uzs": 400_000}],
    )
    assert await passport_used(p.id) == 400_000

    await cancel_order(order.id)
    assert await passport_used(p.id) == 0          # excluded
    assert await passport_remaining(p.id) == 1_000_000


async def test_sold_total_sets_status_and_profit():
    cust = await _customer()
    p = await create_passport("H", "AA3333333")
    order = await create_order(
        customer_id=cust.telegram_id,
        passport_id=p.id,
        platform="yandex",
        items=[{"product_name": "X", "qty": 1, "unit_cost_uzs": 200_000}],
    )
    sold = await mark_sold(order.id, total_sale_uzs=300_000)
    assert sold.status == "sold"
    assert sold.total_sale_uzs == 300_000
    assert sold.total_sale_uzs - sold.total_cost_uzs == 100_000


async def test_sold_per_item_sums_total():
    cust = await _customer()
    p = await create_passport("H", "AA4444444")
    order = await create_order(
        customer_id=cust.telegram_id,
        passport_id=p.id,
        platform="ozon",
        items=[
            {"product_name": "A", "qty": 2, "unit_cost_uzs": 100_000},
            {"product_name": "B", "qty": 1, "unit_cost_uzs": 100_000},
        ],
    )
    full = await get_order(order.id)
    item_sales = {full.items[0].id: 150_000, full.items[1].id: 250_000}
    sold = await mark_sold(order.id, item_sales=item_sales)
    # 2*150k + 1*250k = 550k
    assert sold.total_sale_uzs == 550_000


async def test_pending_lists_only_ordered():
    cust = await _customer()
    p = await create_passport("H", "AA5555555")
    o1 = await create_order(
        customer_id=cust.telegram_id, passport_id=p.id, platform="ozon",
        items=[{"product_name": "X", "qty": 1, "unit_cost_uzs": 100_000}],
    )
    o2 = await create_order(
        customer_id=cust.telegram_id, passport_id=p.id, platform="ozon",
        items=[{"product_name": "Y", "qty": 1, "unit_cost_uzs": 100_000}],
    )
    await mark_sold(o2.id, total_sale_uzs=150_000)

    pending = await pending_orders()
    ids = {o.id for o in pending}
    assert o1.id in ids
    assert o2.id not in ids


async def test_calendar_month_excludes_old_orders():
    cust = await _customer()
    p = await create_passport("H", "AA6666666", limit_uzs=1_000_000)
    # an order dated far in the past must NOT count this month
    async with async_session() as session:
        session.add(
            Order(
                customer_id=cust.telegram_id,
                passport_id=p.id,
                platform="ozon",
                status="ordered",
                total_cost_uzs=900_000,
                order_date=datetime(2000, 1, 15),
            )
        )
        await session.commit()
    # current-month order
    await create_order(
        customer_id=cust.telegram_id, passport_id=p.id, platform="ozon",
        items=[{"product_name": "Now", "qty": 1, "unit_cost_uzs": 100_000}],
    )
    assert await passport_used(p.id) == 100_000  # old one excluded


async def test_setlimit_and_lookup_by_number():
    p = await create_passport("H", "AA7777777", limit_uzs=500_000)
    updated = await set_limit(p.id, 999_000)
    assert updated.limit_uzs == 999_000
    by_number = await get_passport("AA7777777")
    assert by_number is not None and by_number.id == p.id
    by_id = await get_passport(p.id)
    assert by_id.id == p.id
