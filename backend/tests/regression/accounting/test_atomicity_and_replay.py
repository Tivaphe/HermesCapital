from datetime import UTC, datetime
from decimal import Decimal

import pytest

from hermes_capital.domain.accounting import (
    DependentTransactionError,
    DuplicateCapitalContributionError,
    IdempotencyConflictError,
)
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money
from hermes_capital.services.accounting import (
    AcquisitionCommand,
    InitialCapitalCommand,
    LedgerService,
    ReversalCommand,
)

REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)
INSTRUMENT = "INSTRUMENT-00000001-0000-4000-8000-000000000001"
LISTING = "LISTING-00000001-0000-4000-8000-000000000001"


def acquisition_command(ledger, *, key: str = "acquisition-atomicity") -> AcquisitionCommand:
    return AcquisitionCommand(
        ledger.context,
        "execution-atomicity",
        INSTRUMENT,
        LISTING,
        "EQUITY",
        Quantity.from_value("5"),
        Money.from_string("250", "EUR"),
        Money.from_string("1250", "EUR"),
        Money.from_string("1.25", "EUR"),
        REFERENCE_TIME,
        key,
        "synthetic-atomicity",
    )


def test_idempotency_is_persistent_and_conflicts_are_rejected(ledger) -> None:
    first = ledger.acquisition()
    replay = ledger.acquisition()

    assert replay.idempotent_replay is True
    assert replay.result_reference == first.result_reference
    assert len(ledger.service.transactions(ledger.fund_id)) == 2

    with pytest.raises(IdempotencyConflictError):
        ledger.acquisition(
            unit_price="250.20",
            gross="1251",
            idempotency_key="acquisition-1",
            execution_id="different-execution",
        )


def test_initial_capital_is_unique_and_authorized(ledger) -> None:
    with pytest.raises(DuplicateCapitalContributionError):
        ledger.service.post_initial_capital(
            InitialCapitalCommand(
                ledger.context,
                ledger.context.initial_capital,
                REFERENCE_TIME,
                "second-initial-capital",
                authorization_context="owner-synthetic-development",
            )
        )


def test_failure_injection_rolls_back_all_journal_side_effects(ledger) -> None:
    def fail(point: str) -> None:
        if point == "after_first_journal_line":
            raise RuntimeError("synthetic failure")

    faulty = LedgerService(ledger.engine, ledger.clock, failure_injector=fail)
    with pytest.raises(RuntimeError, match="synthetic failure"):
        faulty.apply_acquisition(acquisition_command(ledger))

    assert len(ledger.service.transactions(ledger.fund_id)) == 1
    assert ledger.service.replay(ledger.fund_id).cash(
        ledger.account_id, "EUR"
    ) == Money.from_string("10000", "EUR")

    posted = ledger.service.apply_acquisition(acquisition_command(ledger))
    assert posted.idempotent_replay is False
    assert len(ledger.service.transactions(ledger.fund_id)) == 2


def test_reversal_is_compensating_and_rebuilds_the_prior_projection(ledger) -> None:
    acquired = ledger.acquisition()
    disposed = ledger.disposal()
    before_disposal = ledger.service.replay(ledger.fund_id, upto_sequence=acquired.ledger_sequence)

    reversal = ledger.service.reverse_transaction(
        ReversalCommand(
            ledger.context,
            disposed.transaction_id or "",
            "Synthetic correction of the latest disposal",
            "owner-synthetic-development",
            REFERENCE_TIME,
            "reversal-disposal-1",
            "synthetic-reversal",
        )
    )
    after_reversal = ledger.service.replay(ledger.fund_id)

    assert reversal.operation_type == "REVERSAL"
    assert after_reversal.quantity(ledger.account_id, INSTRUMENT, LISTING).value == Decimal("5")
    assert after_reversal.cost(ledger.account_id, INSTRUMENT, LISTING) == Money.from_string(
        "1250", "EUR"
    )
    assert after_reversal.cash(ledger.account_id, "EUR") == before_disposal.cash(
        ledger.account_id, "EUR"
    )
    assert after_reversal.realized_gains == Decimal("0")
    assert len(ledger.service.transactions(ledger.fund_id)) == 4


def test_conservative_reversal_policy_rejects_dependent_history(ledger) -> None:
    acquired = ledger.acquisition()
    ledger.disposal()

    with pytest.raises(DependentTransactionError):
        ledger.service.reverse_transaction(
            ReversalCommand(
                ledger.context,
                acquired.transaction_id or "",
                "Dependent synthetic correction",
                "owner-synthetic-development",
                REFERENCE_TIME,
                "reversal-acquisition-1",
                "synthetic-reversal",
            )
        )
