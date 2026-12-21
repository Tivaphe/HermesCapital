import pytest

from hermes_capital.domain.portfolio import Account, AccountStatus, AccountType


def test_closed_account_requires_closure_timestamp() -> None:
    with pytest.raises(ValueError):
        Account(
            "ACCOUNT-00001600-0000-4000-8000-000000001600",
            "FUND-00001600-0000-4000-8000-000000001600",
            "Closed",
            AccountType.SECURITIES,
            status=AccountStatus.CLOSED,
        )
