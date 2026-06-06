"""Passport persistence + limit logic (calendar_month / rolling_30)."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import List, Optional

from sqlalchemy import func, or_, select

from config import settings
from db import async_session
from db.models import Order, Passport


def period_start(now: Optional[datetime] = None) -> datetime:
    """Start of the limit window for the configured LIMIT_MODE."""
    now = now or datetime.now()
    if settings.limit_mode == "rolling_30":
        return now - timedelta(days=30)
    # calendar_month (default): first day of the current month
    return datetime(now.year, now.month, 1)


async def list_passports(active_only: bool = True) -> List[Passport]:
    async with async_session() as session:
        stmt = select(Passport).order_by(Passport.id)
        if active_only:
            stmt = stmt.where(Passport.is_active.is_(True))
        return list((await session.execute(stmt)).scalars().all())


async def get_passport(identifier: str | int) -> Optional[Passport]:
    """Look up a passport by numeric id or by passport_number."""
    async with async_session() as session:
        if isinstance(identifier, int) or str(identifier).isdigit():
            by_id = await session.get(Passport, int(identifier))
            if by_id:
                return by_id
        stmt = select(Passport).where(Passport.passport_number == str(identifier))
        return (await session.execute(stmt)).scalar_one_or_none()


async def create_passport(
    holder_name: str,
    passport_number: str,
    limit_uzs: Optional[int] = None,
    notes: Optional[str] = None,
) -> Passport:
    async with async_session() as session:
        passport = Passport(
            holder_name=holder_name,
            passport_number=passport_number,
            limit_uzs=limit_uzs
            if limit_uzs is not None
            else settings.default_passport_limit_uzs,
            notes=notes,
            is_active=True,
        )
        session.add(passport)
        await session.commit()
        await session.refresh(passport)
        return passport


async def set_limit(passport_id: int, limit_uzs: int) -> Optional[Passport]:
    async with async_session() as session:
        passport = await session.get(Passport, passport_id)
        if passport is None:
            return None
        passport.limit_uzs = limit_uzs
        await session.commit()
        await session.refresh(passport)
        return passport


async def passport_used(passport_id: int) -> int:
    """Sum of total_cost_uzs for non-cancelled orders in the current window."""
    start = period_start()
    async with async_session() as session:
        stmt = select(func.coalesce(func.sum(Order.total_cost_uzs), 0)).where(
            Order.passport_id == passport_id,
            Order.status != "cancelled",
            Order.order_date >= start,
        )
        return int((await session.execute(stmt)).scalar_one())


async def passport_remaining(passport_id: int) -> int:
    async with async_session() as session:
        passport = await session.get(Passport, passport_id)
        if passport is None:
            return 0
        limit = passport.limit_uzs
    return limit - await passport_used(passport_id)
