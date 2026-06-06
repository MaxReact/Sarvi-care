"""Phone number normalization for Uzbekistan numbers -> 998XXXXXXXXX."""
from __future__ import annotations

import re
from typing import Optional


def normalize_phone(raw: Optional[str]) -> Optional[str]:
    """Normalize a phone string to the canonical 998XXXXXXXXX form.

    Strips '+', spaces, dashes, parentheses. Accepts inputs like:
      +998 90 123 45 67, 998901234567, 901234567, 0901234567.
    Returns None if the result is not a valid 12-digit 998 number.
    """
    if not raw:
        return None

    digits = re.sub(r"\D", "", raw)

    # Local 9-digit number (e.g. 901234567) -> prepend country code.
    if len(digits) == 9:
        digits = "998" + digits
    # Leading 0 + 9 digits (0901234567) -> drop the 0, prepend 998.
    elif len(digits) == 10 and digits.startswith("0"):
        digits = "998" + digits[1:]
    # 00998... international prefix
    elif digits.startswith("00998"):
        digits = digits[2:]

    if len(digits) == 12 and digits.startswith("998"):
        return digits

    return None
