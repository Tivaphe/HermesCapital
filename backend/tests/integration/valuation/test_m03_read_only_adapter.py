from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from hermes_capital.core.clock import FrozenClock
from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.money import Money
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.migrations import upgrade_database
from hermes_capital.services.accounting import (
    AccountingContext,
    InitialCapitalCommand,
    LedgerService,
)
from hermes_capital.services.valuation import M03AccountingSnapshotAdapter

NOW = datetime(2026, 1, 2, 15, tzinfo=UTC)


def _context() -> AccountingContext:
    return AccountingContext(
        experiment_id=ExperimentId("EXPERIMENT-00000000-0000-4000-8000-000000000051"),
        fund_id=FundId("FUND-00000000-0000-4000-8000-000000000051"),
        account_id=AccountId("ACCOUNT-00000000-0000-4000-8000-000000000051"),
        experiment_name="M05 adapter test",
        fund_name="M05 adapter fund",
        account_name="M05 adapter account",
        initial_capital=Money(Decimal("10000"), "EUR"),
    )


def test_m03_adapter_reads_a_coherent_revision_without_writes(tmp_path: Path) -> None:
    database = tmp_path / "adapter.sqlite3"
    upgrade_database(Path(__file__).parents[4], database)
    engine = create_sqlite_engine(database)
    try:
        clock = FrozenClock(NOW)
        ledger = LedgerService(engine, clock)
        context = _context()
        ledger.register_context(context, created_at=NOW)
        ledger.post_initial_capital(
            InitialCapitalCommand(
                context, Money(Decimal("10000"), "EUR"), NOW, "m05-adapter-capital"
            )
        )
        before = ledger.replay(str(context.fund_id)).to_dict()
        rows_before = len(ledger.transactions(str(context.fund_id)))

        snapshot = M03AccountingSnapshotAdapter().snapshot(ledger, str(context.fund_id))

        after = ledger.replay(str(context.fund_id)).to_dict()
        rows_after = len(ledger.transactions(str(context.fund_id)))
    finally:
        engine.dispose()

    assert snapshot.accounting_revision == 1
    assert snapshot.initial_capital == Money(Decimal("10000"), "EUR")
    assert snapshot.cash[0].settled == Money(Decimal("10000"), "EUR")
    assert snapshot.integrity_ok is True
    assert before == after
    assert rows_before == rows_after == 1
