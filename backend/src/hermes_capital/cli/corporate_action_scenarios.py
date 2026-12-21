"""Offline M07 CLI scenario used as a deterministic diagnostic."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from hermes_capital.core.clock import FrozenClock
from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.corporate_actions import (
    ActionProvenance,
    CorporateAction,
    CorporateActionType,
    FractionPolicy,
    IncomeKind,
    WithholdingMode,
)
from hermes_capital.domain.money import Money
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.migrations import upgrade_database
from hermes_capital.services.accounting import (
    AccountingContext,
    AcquisitionCommand,
    InitialCapitalCommand,
    LedgerService,
)
from hermes_capital.services.corporate_actions import CorporateActionService


def run_m07_demo(project_root: Path) -> dict[str, object]:
    """Run a dividend, payment and split entirely in an isolated temp database."""

    t0 = datetime(2026, 1, 2, 12, tzinfo=UTC)
    with TemporaryDirectory(prefix="hermes-m07-demo-") as directory:
        database = Path(directory) / "capital.sqlite3"
        upgrade_database(project_root, database)
        engine = create_sqlite_engine(database)
        clock = FrozenClock(t0)
        context = AccountingContext(
            experiment_id=ExperimentId("EXPERIMENT-M07-CLI"),
            fund_id=FundId("FUND-M07-CLI"),
            account_id=AccountId("ACCOUNT-M07-CLI"),
            experiment_name="M07 CLI synthetic scenario",
            fund_name="M07 CLI fund",
            account_name="M07 CLI account",
            initial_capital=Money(Decimal("10000"), "EUR"),
            protocol_version="0.7.0-dev",
        )
        ledger = LedgerService(engine, clock)
        ledger.register_context(context)
        ledger.post_initial_capital(
            InitialCapitalCommand(context, context.initial_capital, t0, "m07-cli-capital")
        )
        ledger.apply_acquisition(
            AcquisitionCommand(
                context,
                "m07-cli-acquisition",
                "INSTRUMENT-M07-CLI",
                "LISTING-M07-CLI",
                "EQUITY",
                Quantity(Decimal("10")),
                Money(Decimal("100"), "EUR"),
                Money(Decimal("1000"), "EUR"),
                Money.zero("EUR"),
                t0,
                "m07-cli-acquisition-key",
                "m07-cli-acquisition",
            )
        )
        service = CorporateActionService(ledger, clock)
        action = CorporateAction(
            action_id="M07-CLI-DIVIDEND",
            revision=1,
            instrument_id="INSTRUMENT-M07-CLI",
            listing_id="LISTING-M07-CLI",
            instrument_class="EQUITY",
            action_type=CorporateActionType.DIVIDEND,
            announcement_at=t0,
            ex_date=t0 + timedelta(days=2),
            record_date=t0 + timedelta(days=2),
            payment_date=t0 + timedelta(days=3),
            effective_at=t0 + timedelta(days=2),
            known_at=t0,
            system_available_at=t0,
            recorded_at=t0,
            provenance=ActionProvenance("synthetic.m07", "m07-cli-dividend", t0),
            income_kind=IncomeKind.ORDINARY,
            gross_amount_per_unit=Money(Decimal("2"), "EUR"),
            withholding_mode=WithholdingMode.RATE,
            withholding_rate=Decimal("0.10"),
        )
        announced = service.announce(action)
        clock.advance(timedelta(days=2))
        accrued = service.process_income(action.action_id, context)
        clock.advance(timedelta(days=1))
        entitlement_id = service.entitlements(str(context.fund_id))[0]["entitlement_id"]
        paid = service.pay_income(str(entitlement_id), context)
        split = CorporateAction(
            action_id="M07-CLI-SPLIT",
            revision=1,
            instrument_id="INSTRUMENT-M07-CLI",
            listing_id="LISTING-M07-CLI",
            instrument_class="EQUITY",
            action_type=CorporateActionType.SPLIT,
            announcement_at=clock.now(),
            effective_at=clock.now(),
            known_at=clock.now(),
            system_available_at=clock.now(),
            recorded_at=clock.now(),
            provenance=ActionProvenance("synthetic.m07", "m07-cli-split", clock.now()),
            ratio_numerator=Decimal("2"),
            ratio_denominator=Decimal("1"),
            fraction_policy=FractionPolicy.NOT_APPLICABLE,
        )
        service.announce(split)
        split_result = service.process_split(split.action_id, context)
        reconciliation = service.reconcile(str(context.fund_id))
        payload = {
            "mode": "M07 / SYNTHETIC / OFFLINE",
            "database_isolated": True,
            "announced": announced.to_dict(),
            "accrued": accrued.to_dict(),
            "paid": paid.to_dict(),
            "split": split_result.to_dict(),
            "projection": ledger.replay(str(context.fund_id)).to_dict(),
            "reconciliation": reconciliation.to_dict(),
        }
        engine.dispose()
        return payload
