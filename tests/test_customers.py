"""Tests for customer upsert keyed by phone."""
import pytest

from services import get_customer, get_customer_by_phone, set_language, upsert_customer

pytestmark = pytest.mark.asyncio


async def test_create_new_customer():
    customer, created = await upsert_customer(
        telegram_id=111,
        phone="998901234567",
        language="uz",
        full_name="Ali Valiyev",
        region="Toshkent",
        address="Chilonzor 5",
        instagram="ali_ig",
    )
    assert created is True
    assert customer.telegram_id == 111
    assert customer.full_name == "Ali Valiyev"
    assert customer.language == "uz"

    fetched = await get_customer(111)
    assert fetched is not None
    assert fetched.phone == "998901234567"


async def test_upsert_same_phone_updates_not_duplicates():
    await upsert_customer(
        telegram_id=111,
        phone="998901234567",
        language="uz",
        full_name="Ali",
        region="Toshkent",
    )
    # Same phone, different telegram_id and language -> update existing row.
    customer, created = await upsert_customer(
        telegram_id=999,
        phone="998901234567",
        language="ru",
    )
    assert created is False
    assert customer.telegram_id == 999          # tg id moved
    assert customer.language == "ru"            # language updated
    assert customer.full_name == "Ali"          # untouched fields kept
    assert customer.region == "Toshkent"

    by_phone = await get_customer_by_phone("998901234567")
    assert by_phone.telegram_id == 999


async def test_partial_update_keeps_other_fields():
    await upsert_customer(
        telegram_id=111,
        phone="998901112233",
        language="uz",
        full_name="Dilnoza",
        instagram="dil_ig",
    )
    customer, created = await upsert_customer(
        telegram_id=111,
        phone="998901112233",
        language="uz",
        address="Yunusobod 12",
    )
    assert created is False
    assert customer.address == "Yunusobod 12"
    assert customer.full_name == "Dilnoza"      # not overwritten with None
    assert customer.instagram == "dil_ig"


async def test_set_language():
    await upsert_customer(
        telegram_id=111, phone="998901234567", language="uz", full_name="X"
    )
    await set_language(111, "ru")
    customer = await get_customer(111)
    assert customer.language == "ru"


async def test_get_missing_customer_returns_none():
    assert await get_customer(424242) is None
    assert await get_customer_by_phone("998000000000") is None
