"""Customer persistence: upsert by phone (unique key)."""
from __future__ import annotations

from typing import Optional

from sqlalchemy import select

from db import async_session
from db.models import Customer


async def get_customer(telegram_id: int) -> Optional[Customer]:
    async with async_session() as session:
        return await session.get(Customer, telegram_id)


async def get_customer_by_phone(phone: str) -> Optional[Customer]:
    async with async_session() as session:
        result = await session.execute(
            select(Customer).where(Customer.phone == phone)
        )
        return result.scalar_one_or_none()


async def set_language(telegram_id: int, language: str) -> None:
    async with async_session() as session:
        customer = await session.get(Customer, telegram_id)
        if customer:
            customer.language = language
            await session.commit()


async def upsert_customer(
    *,
    telegram_id: int,
    phone: str,
    language: str,
    full_name: Optional[str] = None,
    region: Optional[str] = None,
    address: Optional[str] = None,
    telegram_username: Optional[str] = None,
    instagram: Optional[str] = None,
) -> tuple[Customer, bool]:
    """Insert or update a customer keyed by phone (unique).

    Returns (customer, created) where ``created`` is True for a new record.
    The same phone can belong to only one telegram account; if the phone
    already exists we update its fields (including a changed telegram_id).
    """
    async with async_session() as session:
        # Match on phone first (the business unique key), then telegram_id.
        result = await session.execute(
            select(Customer).where(Customer.phone == phone)
        )
        customer = result.scalar_one_or_none()
        if customer is None:
            customer = await session.get(Customer, telegram_id)

        created = customer is None
        if created:
            customer = Customer(telegram_id=telegram_id, phone=phone)
            session.add(customer)

        customer.telegram_id = telegram_id
        customer.phone = phone
        customer.language = language
        if full_name is not None:
            customer.full_name = full_name
        if region is not None:
            customer.region = region
        if address is not None:
            customer.address = address
        if telegram_username is not None:
            customer.telegram_username = telegram_username
        if instagram is not None:
            customer.instagram = instagram

        await session.commit()
        await session.refresh(customer)
        return customer, created
