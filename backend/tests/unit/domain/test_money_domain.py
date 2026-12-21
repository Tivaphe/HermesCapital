from decimal import Decimal

import pytest

from hermes_capital.domain.common.precision import RoundingPolicy
from hermes_capital.domain.money import Money


def test_money_arithmetic_and_comparison() -> None:
    value = Money(Decimal("100.00"), "EUR")
    other = Money(Decimal("25.50"), "EUR")

    assert (value - other).amount == Decimal("74.50")
    assert (-other).amount == Decimal("-25.50")
    assert (other * Decimal("2")).amount == Decimal("51.00")
    assert (value / 4).amount == Decimal("25.00")
    assert value > other


def test_money_quantization_and_round_trip() -> None:
    value = Money.from_string("1.235", "EUR")

    assert value.quantize("0.01", rounding=RoundingPolicy.HALF_UP).amount == Decimal("1.24")
    assert Money.from_dict(value.to_dict()) == value


def test_order_comparison_between_currencies_is_rejected() -> None:
    with pytest.raises(ValueError):
        _ = Money(Decimal("1"), "EUR") < Money(Decimal("1"), "USD")


def test_money_rejects_float_coefficients() -> None:
    with pytest.raises(ValueError):
        _ = Money(Decimal("1"), "EUR") * 0.5  # type: ignore[operator]
