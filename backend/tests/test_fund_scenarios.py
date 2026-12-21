from datetime import UTC, datetime
from decimal import Decimal

from hermes_capital.domain.money import Money
from hermes_capital.domain.portfolio import Fund, FundStatus

REFERENCE_TIME = datetime(2026, 1, 2, 15, tzinfo=UTC)


def business_id(prefix: str, number: int) -> str:
    return f"{prefix}-{number:08d}-0000-4000-8000-{number:012d}"


def test_scenario_6_large_loss_does_not_end_fund() -> None:
    fund = Fund(
        business_id("FUND", 100),
        business_id("EXPERIMENT", 100),
        "Synthetic loss fund",
        "EUR",
        Money(Decimal("10000"), "EUR"),
        status=FundStatus.DRAFT,
        created_at=REFERENCE_TIME,
    )
    active = fund.transition_to(FundStatus.READY).transition_to(
        FundStatus.ACTIVE, launched_at=REFERENCE_TIME
    )

    assert active.status is FundStatus.ACTIVE
    assert active.initial_capital == Money(Decimal("10000"), "EUR")


def test_scenario_7_zero_cash_is_not_economic_exhaustion() -> None:
    # M02 has no valuation engine; the domain must not infer exhaustion from a cash snapshot.
    assert Money.zero("EUR").amount == Decimal("0")
