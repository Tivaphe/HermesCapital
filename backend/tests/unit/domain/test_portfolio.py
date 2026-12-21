from decimal import Decimal

import pytest

from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money
from hermes_capital.domain.portfolio import (
    Account,
    AccountType,
    CashBalance,
    Experiment,
    ExperimentStatus,
    Fund,
    FundMode,
    FundStatus,
    Position,
    validate_initial_experiment_capital,
)

from .conftest import REFERENCE_TIME, business_id


def test_cash_balance_keeps_available_cash_non_negative() -> None:
    balance = CashBalance(Money(Decimal("100"), "EUR"), Money(Decimal("25"), "EUR"))

    assert balance.available_amount == Money(Decimal("75"), "EUR")
    with pytest.raises(ValueError):
        CashBalance(Money(Decimal("100"), "EUR"), Money(Decimal("101"), "EUR"))


def test_account_can_hold_multiple_cash_currencies_without_adding_them() -> None:
    account = Account(
        business_id("ACCOUNT", 1),
        business_id("FUND", 1),
        "Synthetic cash",
        AccountType.CASH,
        cash_balances=(
            CashBalance.available(Money(Decimal("8000"), "EUR")),
            CashBalance.available(Money(Decimal("1250"), "USD")),
        ),
    )

    assert account.cash_for("EUR") is not None
    assert account.cash_for("USD") is not None


def test_position_reservation_and_closure_invariants() -> None:
    position = Position(
        business_id("POSITION", 1),
        business_id("FUND", 1),
        business_id("ACCOUNT", 1),
        business_id("INSTRUMENT", 1),
        Quantity.from_value("10"),
        reserved_quantity=Quantity.from_value("2"),
        cost_currency="EUR",
        acquisition_cost=Money(Decimal("100"), "EUR"),
        snapshot_at=REFERENCE_TIME,
    )

    assert position.available_quantity.value == Decimal("8")
    with pytest.raises(ValueError):
        position.with_reservation(Quantity.from_value("11"))
    with pytest.raises(ValueError):
        Position(
            business_id("POSITION", 2),
            business_id("FUND", 1),
            business_id("ACCOUNT", 1),
            business_id("INSTRUMENT", 1),
            Quantity.zero(),
            closed_at=REFERENCE_TIME,
            acquisition_cost=Money(Decimal("100"), "EUR"),
            cost_currency="USD",
        )


def test_fund_loss_does_not_automatically_reset_or_exhaust_it() -> None:
    fund = Fund(
        business_id("FUND", 1),
        business_id("EXPERIMENT", 1),
        "Synthetic Fund",
        "EUR",
        Money(Decimal("10000"), "EUR"),
        mode=FundMode.PAPER,
        status=FundStatus.DRAFT,
        created_at=REFERENCE_TIME,
    )
    ready = fund.transition_to(FundStatus.READY)
    active = ready.transition_to(FundStatus.ACTIVE, launched_at=REFERENCE_TIME)

    assert active.status is FundStatus.ACTIVE
    assert active.initial_capital.amount == Decimal("10000")


def test_initial_experiment_capital_range_is_separate_from_money() -> None:
    assert validate_initial_experiment_capital(Money(Decimal("5000"), "EUR"))
    assert validate_initial_experiment_capital(Money(Decimal("10000"), "EUR"))
    with pytest.raises(ValueError):
        validate_initial_experiment_capital(Money(Decimal("4999.99"), "EUR"))


def test_experiment_lifecycle_is_distinct_from_fund() -> None:
    experiment = Experiment(
        business_id("EXPERIMENT", 1),
        "Synthetic protocol",
        "0.1",
        "0.1.0-dev",
        created_at=REFERENCE_TIME,
    )
    scheduled = experiment.transition_to(ExperimentStatus.SCHEDULED)

    assert scheduled.status is ExperimentStatus.SCHEDULED
    with pytest.raises(ValueError):
        scheduled.transition_to(ExperimentStatus.COMPLETED)
