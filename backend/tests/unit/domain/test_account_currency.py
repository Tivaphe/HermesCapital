from decimal import Decimal

import pytest

from hermes_capital.domain.money import Money
from hermes_capital.domain.portfolio import Account, AccountType, CashBalance

from .conftest import business_id


def test_cash_account_rejects_negative_balance() -> None:
    with pytest.raises(ValueError):
        CashBalance.available(Money(Decimal("-1"), "EUR"))


def test_non_cash_account_can_omit_currency() -> None:
    account = Account(
        business_id("ACCOUNT", 1200),
        business_id("FUND", 1200),
        "Synthetic securities",
        AccountType.SECURITIES,
    )

    assert account.currency is None
