from decimal import Decimal

import pytest

from hermes_capital.domain.common.quantities import Quantity


def test_step_025_is_checked_as_decimal_not_decimal_places() -> None:
    Quantity.from_value("0.50").validate_constraints(step=Decimal("0.25"))
    with pytest.raises(ValueError):
        Quantity.from_value("0.10").validate_constraints(step=Decimal("0.25"))
