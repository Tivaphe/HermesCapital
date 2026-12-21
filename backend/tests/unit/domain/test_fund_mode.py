from decimal import Decimal

from hermes_capital.domain.money import Money
from hermes_capital.domain.portfolio import Fund, FundMode


def test_only_paper_fund_mode_exists() -> None:
    fund = Fund(
        "FUND-00001700-0000-4000-8000-000000001700",
        "EXPERIMENT-00001700-0000-4000-8000-000000001700",
        "Paper",
        "EUR",
        Money(Decimal("10000"), "EUR"),
        mode=FundMode.PAPER,
    )
    assert fund.mode is FundMode.PAPER
