"""End-to-end test of the registration FSM flow using mocked aiogram objects.

We drive the handler functions directly with a real ``FSMContext`` (memory
storage) and lightweight mocks for Message / CallbackQuery, then assert the
resulting customer row in the database.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from bot.handlers import registration as reg
from bot.locales import t
from services import get_customer, upsert_customer

pytestmark = pytest.mark.asyncio

USER_ID = 555
CHAT_ID = 555


def make_state() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=CHAT_ID, user_id=USER_ID)
    return FSMContext(storage=storage, key=key)


def make_message(text=None, contact_phone=None, username="tg_user") -> SimpleNamespace:
    msg = SimpleNamespace()
    msg.text = text
    msg.contact = (
        SimpleNamespace(phone_number=contact_phone) if contact_phone else None
    )
    msg.from_user = SimpleNamespace(id=USER_ID, username=username)
    msg.answer = AsyncMock()
    return msg


def make_callback(data: str) -> SimpleNamespace:
    cb = SimpleNamespace()
    cb.data = data
    cb.from_user = SimpleNamespace(id=USER_ID, username="tg_user")
    cb.answer = AsyncMock()
    cb.message = SimpleNamespace(
        edit_text=AsyncMock(), answer=AsyncMock()
    )
    return cb


async def test_full_registration_flow():
    state = make_state()

    # /start
    start_msg = make_message()
    await reg.cmd_start(start_msg, state)
    assert await state.get_state() == reg.Registration.language.state

    # pick uz
    cb = make_callback("lang:uz")
    await reg.on_language(cb, state)
    assert await state.get_state() == reg.Registration.phone.state
    assert (await state.get_data())["language"] == "uz"

    # share contact (raw +998 ... should normalize)
    await reg.on_contact(make_message(contact_phone="+998 90 123 45 67"), state)
    assert await state.get_state() == reg.Registration.full_name.state

    # name -> region -> address -> instagram
    await reg.on_full_name(make_message(text="Ali Valiyev"), state)
    assert await state.get_state() == reg.Registration.region.state

    await reg.on_region(make_message(text="Toshkent"), state)
    assert await state.get_state() == reg.Registration.address.state

    await reg.on_address(make_message(text="Chilonzor 5"), state)
    assert await state.get_state() == reg.Registration.instagram.state

    await reg.on_instagram(make_message(text="ali_insta"), state)
    assert await state.get_state() is None  # flow finished

    # verify DB
    customer = await get_customer(USER_ID)
    assert customer is not None
    assert customer.phone == "998901234567"
    assert customer.full_name == "Ali Valiyev"
    assert customer.region == "Toshkent"
    assert customer.address == "Chilonzor 5"
    assert customer.instagram == "ali_insta"
    assert customer.language == "uz"
    assert customer.telegram_username == "tg_user"


async def test_instagram_skip_leaves_it_empty():
    state = make_state()
    await reg.cmd_start(make_message(), state)
    await reg.on_language(make_callback("lang:ru"), state)
    await reg.on_contact(make_message(contact_phone="998901112233"), state)
    await reg.on_full_name(make_message(text="Dilnoza"), state)
    await reg.on_region(make_message(text="Samarqand"), state)
    await reg.on_address(make_message(text="Registon 1"), state)

    # press the localized skip button
    skip_text = t("skip_button", "ru")
    await reg.on_instagram(make_message(text=skip_text), state)

    customer = await get_customer(USER_ID)
    assert customer.instagram is None
    assert customer.language == "ru"


async def test_invalid_contact_phone_stays_in_phone_state():
    state = make_state()
    await reg.cmd_start(make_message(), state)
    await reg.on_language(make_callback("lang:uz"), state)

    # a non-998 number cannot be normalized
    msg = make_message(contact_phone="+7 900 111 22 33")
    await reg.on_contact(msg, state)

    # still waiting for a valid phone; user was warned
    assert await state.get_state() == reg.Registration.phone.state
    msg.answer.assert_awaited()
    assert await get_customer(USER_ID) is None


async def test_already_registered_skips_profile_questions():
    # pre-existing complete profile for this phone
    await upsert_customer(
        telegram_id=USER_ID,
        phone="998901234567",
        language="uz",
        full_name="Existing User",
        region="Toshkent",
    )

    state = make_state()
    await reg.cmd_start(make_message(), state)
    await reg.on_language(make_callback("lang:ru"), state)
    await reg.on_contact(make_message(contact_phone="998901234567"), state)

    # recognized as already registered -> flow cleared, no name question
    assert await state.get_state() is None
    customer = await get_customer(USER_ID)
    assert customer.full_name == "Existing User"
    assert customer.language == "ru"  # language refreshed to new choice


async def test_phone_typed_as_text_prompts_to_use_button():
    state = make_state()
    await reg.cmd_start(make_message(), state)
    await reg.on_language(make_callback("lang:uz"), state)

    msg = make_message(text="998901234567")  # typed, not a contact
    await reg.phone_needs_button(msg, state)

    assert await state.get_state() == reg.Registration.phone.state
    msg.answer.assert_awaited()
