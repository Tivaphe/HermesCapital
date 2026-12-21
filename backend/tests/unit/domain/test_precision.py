from decimal import Decimal, getcontext

import pytest

from hermes_capital.domain.common.percentages import BasisPoints, Percentage, Rate
from hermes_capital.domain.common.precision import (
    RoundingPolicy,
    decimal_divide,
    ensure_decimal,
    is_multiple,
    quantize_decimal,
)


def test_percentage_conversions_are_explicit() -> None:
    assert Percentage.from_percent("10").ratio == Decimal("0.10")
    assert Percentage.from_ratio("0.001").percent == Decimal("0.100")
    assert BasisPoints.from_ratio("0.0015").value == Decimal("15.0000")
    assert BasisPoints(Decimal("15")).ratio == Decimal("0.0015")


def test_rate_can_be_above_one_but_not_negative() -> None:
    assert Rate.from_ratio("1.5").ratio == Decimal("1.5")
    with pytest.raises(ValueError):
        Rate.from_ratio("-0.1")


@pytest.mark.parametrize("value", [0.1, True, Decimal("NaN"), Decimal("Infinity")])
def test_financial_decimal_rejects_float_bool_and_non_finite(value: object) -> None:
    with pytest.raises(ValueError):
        ensure_decimal(value, field_name="test")  # type: ignore[arg-type]


def test_quantization_is_explicit() -> None:
    assert quantize_decimal(Decimal("1.235"), "0.01", rounding=RoundingPolicy.HALF_UP) == Decimal(
        "1.24"
    )
    assert quantize_decimal(Decimal("1.235"), "0.01", rounding=RoundingPolicy.DOWN) == Decimal(
        "1.23"
    )


def test_global_decimal_context_is_not_changed() -> None:
    original_precision = getcontext().prec
    result = decimal_divide(Decimal("1"), Decimal("7"))

    assert len(str(result).replace(".", "")) >= 40
    assert getcontext().prec == original_precision


def test_multiple_uses_decimal_remainder() -> None:
    assert is_multiple(Decimal("0.30"), Decimal("0.05")) is True
    assert is_multiple(Decimal("0.31"), Decimal("0.05")) is False
