from decimal import Decimal

import pytest

from hermes_capital.domain.instruments import QuoteUnit


def test_standard_quote_unit_has_identity_multiplier() -> None:
    unit = QuoteUnit.standard("EUR")

    assert unit.code == "EUR"
    assert unit.multiplier_to_currency == Decimal("1")


def test_invalid_quote_unit_multiplier_is_rejected() -> None:
    with pytest.raises(ValueError):
        QuoteUnit("GBp", "GBP", Decimal("0"))
