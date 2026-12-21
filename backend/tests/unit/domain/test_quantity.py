from decimal import Decimal

import pytest

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.quantities import Quantity


def test_integer_and_fractional_quantities() -> None:
    assert Quantity.from_value("10").value == Decimal("10")
    assert Quantity.from_value("0.000000000000000001").value == Decimal("0.000000000000000001")


def test_negative_quantity_is_rejected() -> None:
    with pytest.raises(InvariantViolation):
        Quantity.from_value("-1")


def test_quantity_constraints_do_not_silently_round() -> None:
    quantity = Quantity.from_value("1.25")
    quantity.validate_constraints(step="0.25", allow_fractional=True)
    with pytest.raises(InvariantViolation):
        Quantity.from_value("1.20").validate_constraints(step="0.25")


def test_non_fractional_quantity_requires_integer() -> None:
    with pytest.raises(InvariantViolation):
        Quantity.from_value("1.5").validate_constraints(allow_fractional=False)


def test_order_quantity_must_be_positive() -> None:
    with pytest.raises(InvariantViolation):
        Quantity.zero().require_positive()
