from datetime import UTC, datetime
from decimal import Decimal

import pytest

from hermes_capital.domain.accounting import (
    AccountingPolicy,
    AccountingPolicyError,
    CashReservationState,
    ChartOfAccounts,
    CostBasisPool,
    EntrySide,
    InvalidReservationError,
    JournalLine,
    JournalTransaction,
    PositionReservationState,
    ReservationClosedError,
    UnbalancedTransactionError,
    weighted_average_cost,
)
from hermes_capital.domain.common.identifiers import (
    AccountingPolicyId,
    ExperimentId,
    FundId,
    JournalLineId,
    JournalTransactionId,
)
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money

REFERENCE_TIME = datetime(2026, 1, 2, 15, tzinfo=UTC)
FUND_ID = FundId("FUND-00000001-0000-4000-8000-000000000001")


def test_default_chart_is_typed_and_has_native_cash_accounts() -> None:
    chart = ChartOfAccounts.default(FUND_ID, currencies=("EUR", "USD"))

    assert chart.require_code("3100").account_class.value == "EQUITY"
    assert chart.require_code("CASH_EUR").normal_balance is EntrySide.DEBIT
    assert chart.require_code("CASH_USD").currency == "USD"
    assert chart.require_code("1000").posting_allowed is False


def test_journal_transaction_rejects_unbalanced_lines() -> None:
    chart = ChartOfAccounts.default(FUND_ID)
    cash = chart.require_code("CASH_EUR")
    equity = chart.require_code("3100")
    lines = (
        JournalLine(
            JournalLineId("JOURNAL_LINE-00000001-0000-4000-8000-000000000001"),
            cash.ledger_account_id,
            EntrySide.DEBIT,
            Money(Decimal("10"), "EUR"),
            accounting_classification="TEST",
        ),
        JournalLine(
            JournalLineId("JOURNAL_LINE-00000002-0000-4000-8000-000000000002"),
            equity.ledger_account_id,
            EntrySide.CREDIT,
            Money(Decimal("9"), "EUR"),
            accounting_classification="TEST",
        ),
    )

    with pytest.raises(UnbalancedTransactionError):
        JournalTransaction(
            JournalTransactionId("JOURNAL_TRANSACTION-00000001-0000-4000-8000-000000000001"),
            ExperimentId("EXPERIMENT-00000001-0000-4000-8000-000000000001"),
            FUND_ID,
            "ACCOUNTING_EVENT-00000001-0000-4000-8000-000000000001",
            "TEST",
            "EUR",
            REFERENCE_TIME,
            REFERENCE_TIME,
            1,
            "TEST",
            "test-source",
            "test-correlation",
            "test-idempotency",
            1,
            "test",
            lines,
        )


def test_weighted_average_pool_has_no_residual_after_full_close() -> None:
    pool = CostBasisPool.empty("EUR")
    pool = pool.acquire(Quantity.from_value("3"), Money.from_string("10", "EUR"))
    pool = pool.acquire(Quantity.from_value("2"), Money.from_string("9", "EUR"))

    allocated, remaining = pool.allocate_disposal(Quantity.from_value("5"))

    assert allocated == Money.from_string("19", "EUR")
    assert remaining.quantity.is_zero
    assert remaining.cost == Money.zero("EUR")
    assert weighted_average_cost(Decimal("5"), Decimal("19")) == Decimal("3.8")


def test_reservation_state_is_append_only_and_closes_at_zero() -> None:
    state = CashReservationState.create(Money.from_string("100", "EUR"))
    state = state.consume(Money.from_string("40", "EUR"))
    state = state.release(Money.from_string("60", "EUR"))

    assert state.remaining_amount == Money.zero("EUR")
    with pytest.raises(ReservationClosedError):
        state.consume(Money.from_string("1", "EUR"))


def test_position_reservation_never_exceeds_initial_quantity() -> None:
    state = PositionReservationState.create(Quantity.from_value("2.5"))
    state = state.release(Quantity.from_value("1.25"))

    assert state.remaining_quantity == Quantity.from_value("1.25")
    with pytest.raises(InvalidReservationError):
        state.consume(Quantity.from_value("2"))


def test_accounting_policy_disallows_margin_short_and_external_capital() -> None:
    with pytest.raises(AccountingPolicyError):
        AccountingPolicy(
            AccountingPolicyId("ACCOUNTING_POLICY-00000001-0000-4000-8000-000000000001"),
            1,
            allow_margin=True,
        )
