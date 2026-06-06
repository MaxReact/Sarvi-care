"""Customer registration flow (2 languages): /start -> language -> phone -> profile."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from services import get_customer_by_phone, normalize_phone, upsert_customer

from ..keyboards import language_keyboard, phone_keyboard, skip_keyboard
from ..locales import DEFAULT_LANG, t

router = Router()


class Registration(StatesGroup):
    language = State()
    phone = State()
    full_name = State()
    region = State()
    address = State()
    instagram = State()


async def _lang(state: FSMContext) -> str:
    data = await state.get_data()
    return data.get("language", DEFAULT_LANG)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(Registration.language)
    await message.answer(t("welcome", DEFAULT_LANG))
    await message.answer(
        t("choose_language", DEFAULT_LANG), reply_markup=language_keyboard()
    )


@router.callback_query(F.data.startswith("lang:"))
async def on_language(callback: CallbackQuery, state: FSMContext) -> None:
    lang = callback.data.split(":", 1)[1]
    if lang not in ("uz", "ru"):
        lang = DEFAULT_LANG
    await state.update_data(language=lang)
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(t("language_set", lang))
        await state.set_state(Registration.phone)
        await callback.message.answer(
            t("ask_phone", lang), reply_markup=phone_keyboard(lang)
        )


@router.message(Registration.phone, F.contact)
async def on_contact(message: Message, state: FSMContext) -> None:
    lang = await _lang(state)
    phone = normalize_phone(message.contact.phone_number)
    if not phone:
        await message.answer(t("invalid_phone", lang))
        return

    username = message.from_user.username if message.from_user else None
    existing = await get_customer_by_phone(phone)
    if existing and existing.full_name:
        # Already a complete profile -> just refresh language/username.
        customer, _ = await upsert_customer(
            telegram_id=message.from_user.id,
            phone=phone,
            language=lang,
            telegram_username=username,
        )
        await state.clear()
        await message.answer(
            t("already_registered", lang, name=customer.full_name),
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    await state.update_data(phone=phone, telegram_username=username)
    await state.set_state(Registration.full_name)
    await message.answer(
        t("ask_full_name", lang), reply_markup=ReplyKeyboardRemove()
    )


@router.message(Registration.phone)
async def phone_needs_button(message: Message, state: FSMContext) -> None:
    lang = await _lang(state)
    await message.answer(
        t("use_button_for_phone", lang), reply_markup=phone_keyboard(lang)
    )


@router.message(Registration.full_name, F.text)
async def on_full_name(message: Message, state: FSMContext) -> None:
    lang = await _lang(state)
    await state.update_data(full_name=message.text.strip())
    await state.set_state(Registration.region)
    await message.answer(t("ask_region", lang))


@router.message(Registration.region, F.text)
async def on_region(message: Message, state: FSMContext) -> None:
    lang = await _lang(state)
    await state.update_data(region=message.text.strip())
    await state.set_state(Registration.address)
    await message.answer(t("ask_address", lang))


@router.message(Registration.address, F.text)
async def on_address(message: Message, state: FSMContext) -> None:
    lang = await _lang(state)
    await state.update_data(address=message.text.strip())
    await state.set_state(Registration.instagram)
    await message.answer(t("ask_instagram", lang), reply_markup=skip_keyboard(lang))


@router.message(Registration.instagram, F.text)
async def on_instagram(message: Message, state: FSMContext) -> None:
    lang = await _lang(state)
    text = message.text.strip()
    instagram = None if text == t("skip_button", lang) else text

    data = await state.get_data()
    customer, _ = await upsert_customer(
        telegram_id=message.from_user.id,
        phone=data["phone"],
        language=lang,
        full_name=data.get("full_name"),
        region=data.get("region"),
        address=data.get("address"),
        telegram_username=data.get("telegram_username"),
        instagram=instagram,
    )
    await state.clear()
    await message.answer(
        t("registration_done", lang, name=customer.full_name or ""),
        reply_markup=ReplyKeyboardRemove(),
    )
