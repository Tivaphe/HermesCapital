"""Injectable timezone-aware clocks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from hermes_capital.core.exceptions import ConfigurationError


class Clock(Protocol):
    """Clock interface used by application services and tests."""

    def now(self) -> datetime:
        """Return the current instant as an aware UTC datetime."""


def ensure_aware(value: datetime) -> datetime:
    """Reject naive datetimes and normalize aware values to UTC."""

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("A timezone-aware datetime is required")
    return value.astimezone(UTC)


def get_timezone(name: str) -> ZoneInfo:
    """Return a named timezone or raise a configuration error."""

    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ConfigurationError(f"Unknown timezone: {name}", details={"timezone": name}) from exc


def to_timezone(value: datetime, timezone_name: str) -> datetime:
    """Convert an aware instant to a named timezone."""

    return ensure_aware(value).astimezone(get_timezone(timezone_name))


class SystemClock:
    """Production clock backed by the system clock."""

    def now(self) -> datetime:
        return datetime.now(UTC)


@dataclass
class FrozenClock:
    """Deterministic clock for tests and simulations."""

    current: datetime

    def __post_init__(self) -> None:
        self.current = ensure_aware(self.current)

    def now(self) -> datetime:
        return self.current

    def advance(self, duration: timedelta) -> datetime:
        self.current = ensure_aware(self.current + duration)
        return self.current
