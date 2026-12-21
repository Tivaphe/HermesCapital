import pytest

from hermes_capital.domain.common.exceptions import UnknownCurrencyError
from hermes_capital.domain.currencies import CurrencyRegistry


def test_unregistered_currency_is_not_accepted_by_registry_operations() -> None:
    registry = CurrencyRegistry.default()

    with pytest.raises(UnknownCurrencyError):
        registry.require("ZZZ")
