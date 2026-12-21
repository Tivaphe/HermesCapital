import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

pytest.importorskip("sqlalchemy")
pytest.importorskip("alembic")

from hermes_capital.cli.main import app  # noqa: E402

runner = CliRunner()


def test_broker_demo_is_isolated_and_reconciles(tmp_path: Path) -> None:
    output = tmp_path / "broker-demo.json"
    result = runner.invoke(app, ["broker", "demo", "--json", "--output", str(output)])

    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert payload["mode"] == "PAPER / SYNTHETIC / OFFLINE"
    assert payload["authority"] == "M03_LEDGER_ONLY"
    assert payload["filled"]["status"] == "FILLED"
    assert payload["broker_reconciliation"]["status"] == "PASS"
    assert payload["ledger_reconciliation"]["status"] == "PASS"
    assert output.is_file()


def test_cli_init_and_status_are_repeatable(tmp_path: Path) -> None:
    project_root = Path(__file__).parents[3]
    runtime_root = tmp_path / "runtime"

    first = runner.invoke(
        app,
        [
            "init",
            "--project-root",
            str(project_root),
            "--environment",
            "test",
        ],
        env={"HC_RUNTIME_DIR": str(runtime_root)},
    )
    second = runner.invoke(
        app,
        [
            "init",
            "--project-root",
            str(project_root),
            "--environment",
            "test",
        ],
        env={"HC_RUNTIME_DIR": str(runtime_root)},
    )

    assert first.exit_code == 0, first.stdout
    assert second.exit_code == 0, second.stdout
