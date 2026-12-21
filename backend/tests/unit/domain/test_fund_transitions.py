from datetime import UTC, datetime
from decimal import Decimal

import pytest

from hermes_capital.domain.money import Money
from hermes_capital.domain.portfolio import Fund, FundStatus


def test_invalid_fund_transition_is_rejected() -> None:
    now = datetime(2026, 1, 2, tzinfo=UTC)
    fund = Fund(
        "FUND-00000001-0000-4000-8000-000000000001",
        "EXPERIMENT-00000001-0000-4000-8000-000000000001",
        "Synthetic",
        "EUR",
        Money(Decimal("10000"), "EUR"),
        created_at=now,
    )

    with pytest.raises(ValueError):
        fund.transition_to(FundStatus.ACTIVE, launched_at=now)
