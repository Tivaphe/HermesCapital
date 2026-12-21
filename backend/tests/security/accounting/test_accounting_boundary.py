from datetime import UTC, datetime

import pytest
from sqlalchemy import text

from hermes_capital.domain.accounting import (
    AccountingCurrencyMismatchError,
    CrossFundReferenceError,
    InvalidPostingError,
)
from hermes_capital.domain.money import Money
from hermes_capital.services.accounting import InitialCapitalCommand

REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)


def test_service_exposes_only_normalized_operations(ledger) -> None:
    public_methods = {name for name in dir(ledger.service) if not name.startswith("_")}

    assert "post_journal" not in public_methods
    assert "execute_sql" not in public_methods
    assert {
        "post_initial_capital",
        "apply_acquisition",
        "apply_disposal",
        "apply_fx_conversion",
        "replay",
        "reconcile",
    }.issubset(public_methods)


def test_cross_fund_context_cannot_post_to_another_fund(ledger_factory) -> None:
    first = ledger_factory(1)
    second = ledger_factory(2)

    command = InitialCapitalCommand(
        second.context,
        Money.from_string("10000", "EUR"),
        REFERENCE_TIME,
        "cross-fund-capital",
        authorization_context="owner-synthetic-development",
    )
    with pytest.raises(CrossFundReferenceError):
        first.service.post_initial_capital(command)


def test_initial_capital_requires_explicit_authorization_and_exact_eur_amount(ledger) -> None:
    with pytest.raises(InvalidPostingError):
        ledger.service.post_initial_capital(
            InitialCapitalCommand(
                ledger.context,
                ledger.context.initial_capital,
                REFERENCE_TIME,
                "unauthorized-capital",
                authorization_context="",
            )
        )

    other_context = ledger.context
    with pytest.raises(InvalidPostingError):
        ledger.service.post_initial_capital(
            InitialCapitalCommand(
                other_context,
                Money.from_string("9999", "EUR"),
                REFERENCE_TIME,
                "wrong-capital",
                authorization_context="owner-synthetic-development",
            )
        )


def test_non_eur_trade_requires_historical_accounting_amount(ledger) -> None:
    with pytest.raises(AccountingCurrencyMismatchError):
        ledger.acquisition(
            currency="USD",
            unit_price="100",
            gross="500",
            accounting_gross=None,
        )


def test_posted_journal_rows_are_immutable_and_append_only(ledger) -> None:
    result = ledger.acquisition()
    transaction_id = result.transaction_id

    with pytest.raises(Exception, match="immutable"), ledger.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE journal_transactions SET description = 'tampered' "
                "WHERE transaction_id = :transaction_id"
            ),
            {"transaction_id": transaction_id},
        )

    with pytest.raises(Exception, match="cannot be deleted"), ledger.engine.begin() as connection:
        connection.execute(
            text("DELETE FROM journal_transactions WHERE transaction_id = :transaction_id"),
            {"transaction_id": transaction_id},
        )

    assert ledger.service.transactions(ledger.fund_id)[-1]["description"] == (
        "Normalized synthetic acquisition"
    )
