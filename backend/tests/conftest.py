"""Shared isolated fixtures for the Hermes Capital test suite."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pytest

from hermes_capital.core.clock import FrozenClock
from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.migrations import upgrade_database
from hermes_capital.services.accounting import (
    AccountingContext,
    AcquisitionCommand,
    CreateCashReservationCommand,
    DisposalCommand,
    InitialCapitalCommand,
    LedgerService,
)

PROJECT_ROOT = Path(__file__).parents[2]
REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)


def business_id(prefix: str, number: int) -> str:
    """Return a deterministic UUID-shaped identifier for synthetic tests."""

    return f"{prefix}-{number:08d}-0000-4000-8000-{number:012d}"


@dataclass
class LedgerHarness:
    """One isolated migrated database and its explicit synthetic accounting context."""

    service: LedgerService
    context: AccountingContext
    engine: object
    database_path: Path
    clock: FrozenClock

    @property
    def fund_id(self) -> str:
        return str(self.context.fund_id)

    @property
    def account_id(self) -> str:
        return str(self.context.account_id)

    def acquisition(
        self,
        *,
        execution_id: str = "execution-1",
        idempotency_key: str = "acquisition-1",
        instrument_id: str = "INSTRUMENT-00000001-0000-4000-8000-000000000001",
        listing_id: str | None = "LISTING-00000001-0000-4000-8000-000000000001",
        instrument_class: str = "EQUITY",
        quantity: str = "5",
        unit_price: str = "250",
        gross: str = "1250",
        commission: str = "1.25",
        currency: str = "EUR",
        accounting_gross: str | None = None,
        reservation_id: str | None = None,
        fx_reference: str | None = None,
    ):
        return self.service.apply_acquisition(
            AcquisitionCommand(
                self.context,
                execution_id,
                instrument_id,
                listing_id,
                instrument_class,
                Quantity.from_value(quantity),
                Money.from_string(unit_price, currency),
                Money.from_string(gross, currency),
                Money.from_string(commission, "EUR"),
                REFERENCE_TIME,
                idempotency_key,
                f"source-{idempotency_key}",
                None if accounting_gross is None else Money.from_string(accounting_gross, "EUR"),
                reservation_id=reservation_id,
                fx_observation_reference=fx_reference,
            )
        )

    def disposal(
        self,
        *,
        execution_id: str = "disposal-1",
        idempotency_key: str = "disposal-1",
        quantity: str = "2",
        unit_price: str = "300",
        gross: str = "600",
        commission: str = "0.60",
        instrument_id: str = "INSTRUMENT-00000001-0000-4000-8000-000000000001",
        listing_id: str | None = "LISTING-00000001-0000-4000-8000-000000000001",
        instrument_class: str = "EQUITY",
        currency: str = "EUR",
        accounting_gross: str | None = None,
        reservation_id: str | None = None,
        fx_reference: str | None = None,
    ):
        return self.service.apply_disposal(
            DisposalCommand(
                self.context,
                execution_id,
                instrument_id,
                listing_id,
                instrument_class,
                Quantity.from_value(quantity),
                Money.from_string(unit_price, currency),
                Money.from_string(gross, currency),
                Money.from_string(commission, "EUR"),
                REFERENCE_TIME,
                idempotency_key,
                f"source-{idempotency_key}",
                None if accounting_gross is None else Money.from_string(accounting_gross, "EUR"),
                reservation_id=reservation_id,
                fx_observation_reference=fx_reference,
            )
        )

    def cash_reservation(
        self,
        amount: str = "1300",
        *,
        reservation_id: str = "RESERVATION-00000001-0000-4000-8000-000000000001",
        idempotency_key: str = "cash-reservation-1",
        expiry_at: datetime | None = None,
    ):
        return self.service.create_cash_reservation(
            CreateCashReservationCommand(
                self.context,
                Money.from_string(amount, "EUR"),
                REFERENCE_TIME,
                idempotency_key,
                "synthetic-cash-reservation",
                reservation_id=reservation_id,
                expiry_at=expiry_at,
            )
        )


@pytest.fixture
def ledger_factory(tmp_path: Path) -> Callable[..., LedgerHarness]:
    """Create isolated M03 ledgers without touching the repository runtime."""

    resources: list[LedgerHarness] = []

    def factory(number: int = 1, initial_capital: str = "10000") -> LedgerHarness:
        database_path = tmp_path / f"accounting-{number}.sqlite3"
        upgrade_database(PROJECT_ROOT, database_path)
        engine = create_sqlite_engine(database_path)
        clock = FrozenClock(REFERENCE_TIME)
        context = AccountingContext(
            experiment_id=ExperimentId(business_id("EXPERIMENT", number)),
            fund_id=FundId(business_id("FUND", number)),
            account_id=AccountId(business_id("ACCOUNT", number)),
            experiment_name=f"Synthetic M03 experiment {number}",
            fund_name=f"Synthetic M03 fund {number}",
            account_name=f"Synthetic M03 account {number}",
            initial_capital=Money.from_string(initial_capital, "EUR"),
        )
        service = LedgerService(engine, clock)
        service.register_context(context)
        service.post_initial_capital(
            InitialCapitalCommand(
                context,
                context.initial_capital,
                REFERENCE_TIME,
                f"initial-capital-{number}",
            )
        )
        harness = LedgerHarness(service, context, engine, database_path, clock)
        resources.append(harness)
        return harness

    yield factory
    for resource in resources:
        resource.engine.dispose()  # type: ignore[attr-defined]


@pytest.fixture
def ledger(ledger_factory: Callable[..., LedgerHarness]) -> LedgerHarness:
    """One registered synthetic fund with its authorized initial capital."""

    return ledger_factory()
