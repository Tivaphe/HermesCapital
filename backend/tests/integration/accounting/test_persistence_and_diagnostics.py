import json
import sqlite3
from pathlib import Path

from typer.testing import CliRunner

from hermes_capital.cli.main import app
from hermes_capital.core.clock import FrozenClock
from hermes_capital.infrastructure.database.backup import backup_database
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.health import inspect_database
from hermes_capital.infrastructure.database.migrations import current_revision, migration_head
from hermes_capital.services.accounting import LedgerService

runner = CliRunner()
PROJECT_ROOT = Path(__file__).parents[4]


def test_m03_migration_is_applied_without_changing_m01(ledger) -> None:
    status = inspect_database(PROJECT_ROOT, ledger.database_path)

    assert status.current_revision == "0006_api_security"
    assert status.head_revision == "0006_api_security"
    assert status.integrity == "ok"
    assert status.foreign_keys is True
    assert current_revision(PROJECT_ROOT, ledger.database_path) == "0006_api_security"
    assert migration_head(PROJECT_ROOT) == "0006_api_security"
    with sqlite3.connect(ledger.database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
    assert len(tables) == 34
    assert {"journal_transactions", "journal_lines", "idempotency_records"}.issubset(tables)
    assert {
        "corporate_action_revisions",
        "corporate_action_processing",
        "corporate_action_entitlements",
        "corporate_action_payments",
    }.issubset(tables)
    assert {"orders", "order_events", "broker_executions"}.issubset(tables)


def test_backup_and_restore_rebuild_the_same_projection(ledger, tmp_path: Path) -> None:
    ledger.acquisition()
    ledger.disposal()
    target = tmp_path / "restored" / "capital.sqlite3"

    report = backup_database(ledger.database_path, target)
    restored_engine = create_sqlite_engine(target)
    try:
        restored_service = LedgerService(
            restored_engine,
            FrozenClock(ledger.clock.now()),
        )
        original_projection = ledger.service.replay(ledger.fund_id).to_dict()
        restored_projection = restored_service.replay(ledger.fund_id).to_dict()
        assert report.integrity == "ok"
        assert report.target == target.resolve()
        assert report.page_count > 0
        assert inspect_database(PROJECT_ROOT, target).integrity == "ok"
        assert restored_projection == original_projection
    finally:
        restored_engine.dispose()

    with sqlite3.connect(target) as connection:
        restored_rows = connection.execute(
            "SELECT COUNT(*) FROM journal_transactions WHERE fund_id = ?",
            (ledger.fund_id,),
        ).fetchone()[0]
    assert restored_rows == 3
    assert original_projection["ledger_revision"] == 3


def test_read_only_ledger_cli_diagnostic_and_isolated_demo(tmp_path: Path) -> None:
    output = tmp_path / "demo.json"
    demo = runner.invoke(
        app,
        ["ledger", "demo", "--json", "--output", str(output)],
    )

    assert demo.exit_code == 0, demo.stdout
    payload = json.loads(demo.stdout)
    assert payload["mode"] == "DEMO / SYNTHETIC / OFFLINE"
    assert payload["database_isolated"] is True
    assert payload["reconciliation"]["status"] == "PASS"
    assert output.is_file()
    assert json.loads(output.read_text(encoding="utf-8"))["projection"]["ledger_revision"] == 5


def test_ledger_status_does_not_initialize_a_runtime_database(tmp_path: Path) -> None:
    runtime_root = tmp_path / "runtime"
    result = runner.invoke(
        app,
        [
            "ledger",
            "status",
            "--project-root",
            str(PROJECT_ROOT),
            "--environment",
            "test",
            "--json",
        ],
        env={"HC_RUNTIME_DIR": str(runtime_root)},
    )

    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert payload["status"] == "NOT_INITIALIZED"
    assert payload["database"]["exists"] is False
    assert not runtime_root.exists()
