"""Timezone-aware time helpers kept independent from infrastructure."""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from hermes_capital.domain.common.exceptions import TemporalDataError


def ensure_aware_utc(value: datetime) -> datetime:
    """Reject naive timestamps and normalize aware values to UTC."""

    if value.tzinfo is None or value.utcoffset() is None:
        raise TemporalDataError("A timezone-aware datetime is required")
    return value.astimezone(UTC)


def timezone_or_error(name: str) -> ZoneInfo:
    """Resolve an IANA timezone for display or validation."""

    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise TemporalDataError(f"Unknown IANA timezone: {name}") from exc


def to_utc(value: datetime) -> datetime:
    """Normalize a timestamp to UTC."""

    return ensure_aware_utc(value)
