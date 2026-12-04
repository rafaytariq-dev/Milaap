"""Pakistani mobile-number validation and privacy-safe display."""

import re

from app.core.errors import AppError

_SEPARATORS = re.compile(r"[ -]")


def normalize_pk_phone(raw: str) -> str:
    value = _SEPARATORS.sub("", raw.strip())
    if value.startswith("+92"):
        national = value[3:]
    elif value.startswith("92"):
        national = value[2:]
    elif value.startswith("0"):
        national = value[1:]
    else:
        national = value

    if not re.fullmatch(r"3\d{9}", national):
        raise AppError(
            "invalid_phone",
            "Enter a valid Pakistani mobile number, for example 03001234567.",
        )
    return f"+92{national}"


def mask(e164: str) -> str:
    if not re.fullmatch(r"\+923\d{9}", e164):
        raise AppError("invalid_phone", "Cannot mask an invalid Pakistani mobile number.")
    return f"+92 {e164[3]}•• •••{e164[-4:]}"
