"""Server-side validation helpers."""

import re
from datetime import datetime
from typing import Optional

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^\+?[0-9\s\-()]{7,15}$")


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def is_valid_email(email: str) -> bool:
    return bool(email and EMAIL_REGEX.match(email.strip()))


def is_valid_phone(phone: str) -> bool:
    return bool(phone and PHONE_REGEX.match(phone.strip()))


def validate_password(password: str) -> Optional[str]:
    """Return error message if password is weak, else None."""
    if not password or len(password) < 8:
        return "Password must be at least 8 characters long."
    if not any(c.isdigit() for c in password):
        return "Password must include at least one digit."
    if not any(c.isalpha() for c in password):
        return "Password must include at least one letter."
    return None


def parse_date(date_str: str) -> Optional[datetime]:
    """Parse YYYY-MM-DD date string safely."""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d")
    except ValueError:
        return None


def clean_str(value, max_len: int = 200) -> str:
    """Strip whitespace and enforce max length."""
    if value is None:
        return ""
    return str(value).strip()[:max_len]


def parse_positive_int(value, default: int = 1, minimum: int = 1, maximum: int = 50) -> Optional[int]:
    """Parse an integer within [minimum, maximum], or return None if invalid."""
    if value is None or value == "":
        return default
    try:
        num = int(value)
        if num < minimum or num > maximum:
            return None
        return num
    except (ValueError, TypeError):
        return None


def parse_positive_float(value, minimum: float = 0.0) -> Optional[float]:
    """Parse a float >= minimum, or return None if invalid."""
    try:
        num = float(value)
        if num < minimum:
            return None
        return round(num, 2)
    except (ValueError, TypeError):
        return None
