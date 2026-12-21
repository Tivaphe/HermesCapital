from dataclasses import FrozenInstanceError
from decimal import Decimal

import pytest

from hermes_capital.domain.money import Money


def test_addition_preserves_decimal_precision() -> None:
    a = Money(Decimal("0.10"), "EUR")
    b = Money(Decimal("0.20"), "EUR")

    assert (a + b).amount == Decimal("0.30")


def test_subtraction() -> None:
    initial = Money(Decimal("10000.00"), "EUR")
    purchase = Money(Decimal("1250.75"), "EUR")

    assert (initial - purchase).amount == Decimal("8749.25")


def test_currency_mismatch_is_rejected() -> None:
    euros = Money(Decimal("100"), "EUR")
    dollars = Money(Decimal("100"), "USD")

    with pytest.raises(ValueError):
        _ = euros + dollars


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_amount_is_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        Money(Decimal(value), "EUR")


@pytest.mark.parametrize("currency", ["eur", "EU", "EURO", "12A", ""])
def test_invalid_currency_is_rejected(currency: str) -> None:
    with pytest.raises(ValueError):
        Money(Decimal("10"), currency)


def test_float_is_rejected() -> None:
    with pytest.raises(TypeError):
        Money(0.1, "EUR")  # type: ignore[arg-type]


def test_money_is_immutable() -> None:
    value = Money(Decimal("100.00"), "EUR")

    with pytest.raises(FrozenInstanceError):
        value.amount = Decimal("200")  # type: ignore[misc]


def test_negative_money_can_represent_accounting_debit() -> None:
    value = Money(Decimal("42"), "EUR")

    assert (-value).amount == Decimal("-42")


def test_subcent_values_are_not_implicitly_rounded() -> None:
    value = Money(Decimal("0.000001"), "EUR")

    assert value.amount == Decimal("0.000001")
