"""Reusable keyboards for the registration flow."""
from __future__ import annotations

import urllib.parse
from typing import Optional

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from config import settings

from .locales import t


def language_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="lang:uz"),
                InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
            ]
        ]
    )


def phone_keyboard(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text=t("share_phone_button", lang), request_contact=True
                )
            ]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def skip_keyboard(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t("skip_button", lang))]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def buy_button_markup(post, lang: str) -> Optional[InlineKeyboardMarkup]:
    """URL button that opens the owner chat with a prefilled order message.

    Returns None when the post has no buy button.
    """
    if not getattr(post, "has_buy_button", False):
        return None
    label = post.buy_button_text or t("buy_default_label", lang)
    prefill = t("buy_prefill", lang)
    url = (
        f"https://t.me/{settings.owner_username}"
        f"?text={urllib.parse.quote(prefill)}"
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=label, url=url)]]
    )
