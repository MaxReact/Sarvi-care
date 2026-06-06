"""Application configuration loaded from environment (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List

from dotenv import load_dotenv

load_dotenv()


def _parse_admin_ids(raw: str) -> List[int]:
    ids: List[int] = []
    for part in raw.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ids.append(int(part))
        except ValueError:
            continue
    return ids


@dataclass(frozen=True)
class Settings:
    bot_token: str
    admin_ids: List[int] = field(default_factory=list)
    owner_username: str = ""
    limit_mode: str = "calendar_month"
    default_passport_limit_uzs: int = 2_400_000
    database_url: str = "sqlite+aiosqlite:///sarvi_care.db"

    def is_admin(self, telegram_id: int) -> bool:
        return telegram_id in self.admin_ids


def load_settings() -> Settings:
    limit_mode = os.getenv("LIMIT_MODE", "calendar_month").strip() or "calendar_month"
    if limit_mode not in ("calendar_month", "rolling_30"):
        limit_mode = "calendar_month"

    try:
        default_limit = int(os.getenv("DEFAULT_PASSPORT_LIMIT_UZS", "2400000"))
    except ValueError:
        default_limit = 2_400_000

    return Settings(
        bot_token=os.getenv("BOT_TOKEN", "").strip(),
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
        owner_username=os.getenv("OWNER_USERNAME", "").strip().lstrip("@"),
        limit_mode=limit_mode,
        default_passport_limit_uzs=default_limit,
        database_url=os.getenv(
            "DATABASE_URL", "sqlite+aiosqlite:///sarvi_care.db"
        ).strip(),
    )


settings = load_settings()
