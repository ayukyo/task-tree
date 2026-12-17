"""UTC clock and timestamp helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Protocol


class Clock(Protocol):
    """Injectable time source used for lease decisions."""

    def now(self) -> datetime:
        """Return the current instant as a timezone-aware datetime."""


class SystemClock:
    """Production wall clock in UTC."""

    def now(self) -> datetime:
        return datetime.now(timezone.utc)


def normalize_utc(value: datetime) -> datetime:
    """Normalize to UTC and truncate to millisecond precision."""

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("clock must return a timezone-aware datetime")
    utc = value.astimezone(timezone.utc)
    return utc.replace(microsecond=(utc.microsecond // 1000) * 1000)


def format_time(value: datetime) -> str:
    """Format as UTC ISO-8601 with millisecond precision and a Z suffix."""

    return normalize_utc(value).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_time(value: str) -> datetime:
    """Parse a timestamp produced by :func:`format_time`."""

    return datetime.fromisoformat(value.replace("Z", "+00:00"))
