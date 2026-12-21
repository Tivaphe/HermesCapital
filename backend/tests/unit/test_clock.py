from datetime import UTC, datetime, timedelta

import pytest

from hermes_capital.core.clock import FrozenClock, SystemClock, ensure_aware, to_timezone
from hermes_capital.core.exceptions import ConfigurationError


def test_system_clock_is_aware_utc() -> None:
    current = SystemClock().now()

    assert current.tzinfo is not None
    assert current.utcoffset() == timedelta(0)


def test_frozen_clock_is_deterministic() -> None:
    clock = FrozenClock(datetime(2026, 1, 1, 12, tzinfo=UTC))

    assert clock.now().isoformat() == "2026-01-01T12:00:00+00:00"
    assert clock.advance(timedelta(hours=2)).hour == 14


def test_naive_datetime_is_rejected() -> None:
    with pytest.raises(ValueError):
        ensure_aware(datetime(2026, 1, 1))


def test_paris_conversion_handles_winter_offset() -> None:
    value = datetime(2026, 1, 1, 12, tzinfo=UTC)

    assert to_timezone(value, "Europe/Paris").hour == 13


def test_unknown_timezone_is_rejected() -> None:
    with pytest.raises(ConfigurationError):
        to_timezone(datetime.now(UTC), "Not/A_Timezone")
