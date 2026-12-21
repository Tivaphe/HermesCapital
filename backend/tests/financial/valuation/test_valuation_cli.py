import json

from typer.testing import CliRunner

from hermes_capital.cli.main import app

runner = CliRunner()


def test_valuation_demo_is_synthetic_and_returns_reference_nav() -> None:
    result = runner.invoke(app, ["valuation", "demo", "--scenario", "multi-asset", "--json"])

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["mode"] == "DEMO / SYNTHETIC / OFFLINE"
    assert payload["database_isolated"] is True
    assert payload["valuation"]["nav"] == {"amount": "10505", "currency": "EUR"}
    assert payload["valuation"]["simple_return"] == "0.0505"


def test_valuation_demo_missing_data_is_explicitly_partial() -> None:
    result = runner.invoke(app, ["valuation", "demo", "--scenario", "missing-data", "--json"])

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["valuation"]["nav"] is None
    assert payload["valuation"]["status"] == "PARTIAL"
    assert any(issue["code"] == "PRICE_MISSING" for issue in payload["valuation"]["issues"])
