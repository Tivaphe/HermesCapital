from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import text

from hermes_capital.core.clock import FrozenClock
from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.money import Money
from hermes_capital.domain.valuation import AccountingSnapshot, CashSnapshot, ValuationQuery
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.migrations import upgrade_database
from hermes_capital.services.accounting import (
    AccountingContext,
    InitialCapitalCommand,
    LedgerService,
)
from hermes_capital.services.valuation import ValuationService, ValuationSnapshotStore

NOW = datetime(2026, 1, 2, 15, tzinfo=UTC)


def test_valuation_snapshot_is_insert_only_and_survives_reopen(tmp_path: Path) -> None:
    database = tmp_path / "valuation.sqlite3"
    root = Path(__file__).parents[4]
    upgrade_database(root, database)
    engine = create_sqlite_engine(database)
    context = AccountingContext(
        experiment_id=ExperimentId("EXPERIMENT-00000000-0000-4000-8000-000000000052"),
        fund_id=FundId("FUND-00000000-0000-4000-8000-000000000052"),
        account_id=AccountId("ACCOUNT-00000000-0000-4000-8000-000000000052"),
        experiment_name="M05 persistence test",
        fund_name="M05 persistence fund",
        account_name="M05 persistence account",
        initial_capital=Money(Decimal("10000"), "EUR"),
    )
    try:
        ledger = LedgerService(engine, FrozenClock(NOW))
        ledger.register_context(context, created_at=NOW)
        ledger.post_initial_capital(
            InitialCapitalCommand(
                context, Money(Decimal("10000"), "EUR"), NOW, "m05-persistence-capital"
            )
        )
        accounting = AccountingSnapshot(
            str(context.experiment_id),
            str(context.fund_id),
            1,
            "EUR",
            Money(Decimal("10000"), "EUR"),
            cash=(
                CashSnapshot(
                    str(context.account_id),
                    "EUR",
                    Money(Decimal("10000"), "EUR"),
                    Money.zero("EUR"),
                ),
            ),
            realized_gain=Money.zero("EUR"),
            realized_loss=Money.zero("EUR"),
            expenses=Money.zero("EUR"),
        )
        result = ValuationService().value(
            ValuationQuery(
                "REQ-PERSIST-1", str(context.experiment_id), str(context.fund_id), NOW, NOW, NOW
            ),
            accounting,
        )
        store = ValuationSnapshotStore(engine)
        snapshot_id = store.persist(result, NOW)
        replay_id = store.persist(result, NOW)
        stored = store.get(snapshot_id)
        with engine.connect() as connection:
            snapshot_count = connection.execute(
                text("SELECT COUNT(*) FROM valuation_snapshots")
            ).scalar_one()
            ledger_count = connection.execute(
                text("SELECT COUNT(*) FROM journal_transactions")
            ).scalar_one()
    finally:
        engine.dispose()

    assert snapshot_id == replay_id == "SNAPSHOT-REQ-PERSIST-1"
    assert stored is not None
    assert stored["result_json"]
    assert snapshot_count == 1
    assert ledger_count == 1
