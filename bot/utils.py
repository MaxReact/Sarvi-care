"""Small formatting / parsing helpers for admin commands (UZS)."""
from __future__ import annotations

import re
from typing import Optional


def parse_amount(raw: str) -> Optional[int]:
    """Parse a UZS amount: '150000', '150 000', '150.000', '150к' -> 150000.

    Returns None if no digits are present or value is non-positive.
    """
    if raw is None:
        return None
    text = raw.strip().lower()
    multiplier = 1
    if text.endswith(("k", "к", "ming")):
        multiplier = 1000
        text = re.sub(r"(k|к|ming)$", "", text).strip()
    digits = re.sub(r"\D", "", text)
    if not digits:
        return None
    value = int(digits) * multiplier
    return value if value > 0 else None


def parse_qty(raw: str) -> Optional[int]:
    digits = re.sub(r"\D", "", raw or "")
    if not digits:
        return None
    value = int(digits)
    return value if value > 0 else None


def fmt_uzs(amount: Optional[int]) -> str:
    """Format an integer amount with thin grouping: 1500000 -> '1 500 000 so'm'."""
    if amount is None:
        return "—"
    return f"{amount:,}".replace(",", " ") + " so'm"
