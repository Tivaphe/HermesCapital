from decimal import Decimal

import pytest

from hermes_capital.domain.money import Money


def test_money_currency_mismatch_in_division_is_not_relevant_but_addition_is_rejected() -> None:
    euros = Money(Decimal("1"), "EUR")
    dollars = Money(Decimal("1"), "USD")

    with pytest.raises(ValueError):
        _ = euros + dollars
