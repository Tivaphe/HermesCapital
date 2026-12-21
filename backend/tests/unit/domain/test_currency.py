from decimal import Decimal

import pytest

from hermes_capital.domain.common.exceptions import UnknownCurrencyError
from hermes_capital.domain.currencies import Currency, CurrencyRegistry


def test_default_registry_contains_required_currencies_and_three_decimal_currency() -> None:
    registry = CurrencyRegistry.default()

    assert registry.require("EUR").settlement_decimals == 2
    assert registry.require("JPY").settlement_decimals == 0
    assert registry.require("KWD").settlement_decimals == 3


def test_unknown_currency_requires_explicit_extension() -> None:
    registry = CurrencyRegistry.default()
    with pytest.raises(UnknownCurrencyError):
        registry.require("XXX")

    extended = registry.extend(Currency("XTS", "Synthetic test currency", 4))
    assert extended.require("XTS").settlement_decimals == 4
    assert registry.get("XTS") is None


def test_money_does_not_convert_between_currencies_implicitly() -> None:
    from hermes_capital.domain.money import Money

    with pytest.raises(ValueError):
        _ = Money(Decimal("100"), "EUR") + Money(Decimal("100"), "USD")
