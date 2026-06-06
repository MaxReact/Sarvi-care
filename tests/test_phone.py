"""Tests for phone normalization -> 998XXXXXXXXX."""
import pytest

from services.phone import normalize_phone


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("+998 90 123 45 67", "998901234567"),
        ("998901234567", "998901234567"),
        ("901234567", "998901234567"),       # local 9-digit
        ("0901234567", "998901234567"),       # leading 0
        ("00998901234567", "998901234567"),   # 00 intl prefix
        ("+998-90-123-45-67", "998901234567"),
        ("(998) 90 123-45-67", "998901234567"),
        (" 998 90 123 45 67 ", "998901234567"),
    ],
)
def test_valid_numbers(raw, expected):
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "12345",
        "",
        None,
        "+7 900 123 45 67",   # non-998 country code
        "99890123",           # too short
        "9989012345678",      # too long
        "abcdefghi",
    ],
)
def test_invalid_numbers(raw):
    assert normalize_phone(raw) is None
