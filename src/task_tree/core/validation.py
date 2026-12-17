"""Small, dependency-free argument validation helpers."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ..errors import ErrorCode, TaskTreeError

UNSET = object()


def _fail(field: str, message: str) -> None:
    raise TaskTreeError(
        ErrorCode.INVALID_ARGUMENT,
        message,
        details={"field": field},
    )


def require_text(
    value: Any,
    field: str,
    *,
    max_length: int,
    allow_empty: bool = False,
    strip: bool = True,
    single_line: bool = False,
) -> str:
    if not isinstance(value, str):
        _fail(field, f"{field} must be a string.")
    result = value.strip() if strip else value
    if not allow_empty and not result:
        _fail(field, f"{field} must not be empty.")
    if len(result) > max_length:
        _fail(field, f"{field} must be at most {max_length} characters.")
    if "\x00" in result:
        _fail(field, f"{field} must not contain NUL characters.")
    if single_line and any(ord(char) < 32 or ord(char) == 127 for char in result):
        _fail(field, f"{field} must be a single line without control characters.")
    return result


def optional_text(value: Any, field: str, *, max_length: int) -> str | None:
    if value is None:
        return None
    text = require_text(value, field, max_length=max_length, allow_empty=True)
    return text or None


def require_bool(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        _fail(field, f"{field} must be a boolean.")
    return value


def require_int(value: Any, field: str, *, minimum: int, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(field, f"{field} must be an integer.")
    if value < minimum:
        _fail(field, f"{field} must be at least {minimum}.")
    if maximum is not None and value > maximum:
        _fail(field, f"{field} must be at most {maximum}.")
    return value


def require_choice(value: Any, field: str, choices: Iterable[str]) -> str:
    if not isinstance(value, str) or value not in choices:
        allowed = ", ".join(sorted(choices))
        _fail(field, f"{field} must be one of: {allowed}.")
    return value
