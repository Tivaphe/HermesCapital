from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from hermes_capital.domain.currencies import CurrencyRegistry, ExchangeRate


def test_exchange_rate_available_at_cannot_precede_event() -> None:
    registry = CurrencyRegistry.default()
    event = datetime(2026, 1, 2, tzinfo=UTC)

    with pytest.raises(ValueError):
        ExchangeRate(
            registry.require("EUR"),
            registry.require("USD"),
            Decimal("1.1"),
            event,
            event - timedelta(minutes=1),
            "synthetic",
        )
