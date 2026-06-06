"""Order persistence: create (ordered), mark sold, cancel, list pending."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from db import async_session
from db.models import Order, OrderItem


async def create_order(
    *,
    customer_id: int,
    passport_id: int,
    platform: str,
    items: Sequence[dict],
    notes: Optional[str] = None,
) -> Order:
    """Create an ``ordered`` order. ``items`` = [{product_name, qty, unit_cost_uzs}].

    total_cost_uzs is computed from the items (mandatory cost).
    """
    total_cost = sum(int(i["qty"]) * int(i["unit_cost_uzs"]) for i in items)
    async with async_session() as session:
        order = Order(
            customer_id=customer_id,
            passport_id=passport_id,
            platform=platform,
            status="ordered",
            order_date=datetime.now(),
            total_cost_uzs=total_cost,
            notes=notes,
        )
        for i in items:
            order.items.append(
                OrderItem(
                    product_name=i["product_name"],
                    qty=int(i["qty"]),
                    unit_cost_uzs=int(i["unit_cost_uzs"]),
                )
            )
        session.add(order)
        await session.commit()
        await session.refresh(order)
        return order


async def get_order(order_id: int) -> Optional[Order]:
    async with async_session() as session:
        stmt = (
            select(Order)
            .where(Order.id == order_id)
            .options(
                selectinload(Order.items),
                selectinload(Order.customer),
                selectinload(Order.passport),
            )
        )
        return (await session.execute(stmt)).scalar_one_or_none()


async def mark_sold(
    order_id: int,
    *,
    total_sale_uzs: Optional[int] = None,
    item_sales: Optional[dict] = None,
) -> Optional[Order]:
    """Mark an order sold.

    Either pass ``total_sale_uzs`` (overall) or ``item_sales`` mapping
    {order_item_id: unit_sale_uzs}; with the latter the total is summed.
    """
    async with async_session() as session:
        stmt = (
            select(Order)
            .where(Order.id == order_id)
            .options(selectinload(Order.items))
        )
        order = (await session.execute(stmt)).scalar_one_or_none()
        if order is None:
            return None

        if item_sales:
            total = 0
            for item in order.items:
                if item.id in item_sales:
                    item.unit_sale_uzs = int(item_sales[item.id])
                total += (item.unit_sale_uzs or 0) * item.qty
            order.total_sale_uzs = total
        elif total_sale_uzs is not None:
            order.total_sale_uzs = int(total_sale_uzs)

        order.status = "sold"
        await session.commit()
        await session.refresh(order)
        return order


async def cancel_order(order_id: int) -> Optional[Order]:
    async with async_session() as session:
        order = await session.get(Order, order_id)
        if order is None:
            return None
        order.status = "cancelled"
        await session.commit()
        await session.refresh(order)
        return order


async def pending_orders() -> List[Order]:
    """Orders still in 'ordered' status (sale price not entered yet)."""
    async with async_session() as session:
        stmt = (
            select(Order)
            .where(Order.status == "ordered")
            .options(selectinload(Order.customer), selectinload(Order.passport))
            .order_by(Order.order_date.desc())
        )
        return list((await session.execute(stmt)).scalars().all())
