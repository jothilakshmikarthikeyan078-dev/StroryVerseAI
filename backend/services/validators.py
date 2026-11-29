"""Input validation and sanitization helpers."""
from __future__ import annotations

import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ALLOWED_LANGUAGES = {"English", "Tamil", "Hindi", "Malayalam", "Spanish"}


def validate_email(email: str) -> str:
    cleaned = (email or "").strip().lower()
    if not EMAIL_RE.match(cleaned) or len(cleaned) > 120:
        raise ValueError("Please provide a valid email address.")
    return cleaned


def validate_username(username: str) -> str:
    cleaned = (username or "").strip()
    if not (3 <= len(cleaned) <= 50) or not re.match(r"^[A-Za-z0-9_.-]+$", cleaned):
        raise ValueError("Username must be 3-50 characters (letters, numbers, _, ., -).")
    return cleaned


def validate_password(password: str) -> str:
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    return password


def validate_non_empty(value: str, field_name: str, max_len: int = 5000) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty.")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_name} exceeds maximum length of {max_len} characters.")
    return cleaned


def validate_language(language: str) -> str:
    cleaned = (language or "English").strip()
    return cleaned if cleaned in ALLOWED_LANGUAGES else "English"
