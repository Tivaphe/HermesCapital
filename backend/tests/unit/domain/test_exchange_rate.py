from datetime import UTC, datetime
from decimal import Decimal

import pytest

from hermes_capital.domain.common.provenance import DataQuality, Provenance
from hermes_capital.domain.currencies import CurrencyRegistry, ExchangeRate
from hermes_capital.domain.money import Money


def test_eur_usd_conversion_and_inverse() -> None:
    registry = CurrencyRegistry.default()
    observed = datetime(2026, 1, 2, 16, tzinfo=UTC)
    provenance = Provenance("synthetic.fixture", observed, observed, quality=DataQuality.FRESH)
    rate = ExchangeRate(
        registry.require("EUR"),
        registry.require("USD"),
        Decimal("1.10"),
        observed,
        observed,
        "synthetic.fixture",
        provenance=provenance,
    )

    assert rate.convert(Money(Decimal("100"), "EUR")) == Money(Decimal("110.00"), "USD")
    assert rate.convert(Money(Decimal("110"), "USD")) == Money(Decimal("100"), "EUR")
    assert rate.inverse().pair == "USD/EUR"


def test_rate_availability_is_not_invented() -> None:
    registry = CurrencyRegistry.default()
    observed = datetime(2026, 1, 2, 9, tzinfo=UTC)
    rate = ExchangeRate(
        registry.require("EUR"),
        registry.require("USD"),
        Decimal("1.10"),
        observed,
        None,
        "synthetic.fixture",
    )

    assert rate.was_available_at(observed) is None


def test_invalid_rates_are_rejected() -> None:
    registry = CurrencyRegistry.default()
    observed = datetime(2026, 1, 2, 9, tzinfo=UTC)

    with pytest.raises(ValueError):
        ExchangeRate(
            registry.require("EUR"), registry.require("USD"), Decimal("0"), observed, observed, "x"
        )
    with pytest.raises(ValueError):
        ExchangeRate(
            registry.require("EUR"), registry.require("USD"), Decimal("1"), observed, observed, ""
        )
