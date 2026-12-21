from typer.testing import CliRunner

from hermes_capital.cli.main import app

runner = CliRunner()


def test_version_command() -> None:
    result = runner.invoke(app, ["version", "--json"])

    assert result.exit_code == 0
    assert "Hermes Capital" in result.stdout
    assert "display_version" in result.stdout


def test_help_command() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "doctor" in result.stdout
    assert "config" in result.stdout
    assert "broker" in result.stdout
