"""Custom filters."""
from __future__ import annotations

from typing import Union

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

from config import settings


class IsAdmin(BaseFilter):
    """Allow only configured ADMIN_IDS (works for messages and callbacks)."""

    async def __call__(self, event: Union[Message, CallbackQuery]) -> bool:
        return bool(event.from_user) and settings.is_admin(event.from_user.id)
