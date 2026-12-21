"""Typer command line interface for Hermes Capital."""

# ruff: noqa: E501

from __future__ import annotations

import json
import tempfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, NoReturn

import typer
from rich.console import Console
from rich.table import Table

from hermes_capital.cli.api import api_app
from hermes_capital.core.clock import FrozenClock
from hermes_capital.core.exceptions import HermesCapitalError
from hermes_capital.core.paths import find_project_root
from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money
from hermes_capital.domain.orders import (
    ListingRule,
    MarketObservation,
    MarketSession,
    OrderIntent,
    OrderSide,
    OrderType,
)
from hermes_capital.infrastructure.database.backup import backup_database
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.health import inspect_database
from hermes_capital.infrastructure.database.migrations import upgrade_database
from hermes_capital.services.accounting import (
    AccountingContext,
    AcquisitionCommand,
    AdjustCashReservationCommand,
    CreateCashReservationCommand,
    DisposalCommand,
    InitialCapitalCommand,
    LedgerService,
)
from hermes_capital.services.broker import (
    BrokerContext,
    BrokerService,
    ProcessObservationCommand,
    SubmitOrderCommand,
)
from hermes_capital.version import DISPLAY_VERSION, __version__

app = typer.Typer(
    name="capital",
    help="Hermes Capital — local autonomous paper investment laboratory.",
    no_args_is_help=True,
    add_completion=False,
)
config_app = typer.Typer(help="Validate and inspect configuration.")
db_app = typer.Typer(help="Administer the local SQLite database.")
ledger_app = typer.Typer(help="Inspect the synthetic double-entry accounting ledger.")
broker_app = typer.Typer(help="Run diagnostics for the offline PAPER broker.")
valuation_app = typer.Typer(help="Calculate synthetic portfolio values and NAV.")
market_app = typer.Typer(help="Acquire, qualify and inspect offline-first market data.")
market_db_app = typer.Typer(help="Administer the independent market.sqlite3 database.")
corporate_actions_app = typer.Typer(help="Inspect M07 corporate actions and investment income.")
app.add_typer(config_app, name="config")
app.add_typer(db_app, name="db")
app.add_typer(ledger_app, name="ledger")
app.add_typer(broker_app, name="broker")
app.add_typer(valuation_app, name="valuation")
app.add_typer(market_app, name="market")
market_app.add_typer(market_db_app, name="db")
app.add_typer(corporate_actions_app, name="corporate-actions")
app.add_typer(api_app, name="api")
console = Console()


def _root(project_root: Path | None) -> Path:
    return project_root.expanduser().resolve() if project_root is not None else find_project_root()


def _fail(error: Exception) -> NoReturn:
    if isinstance(error, HermesCapitalError):
        console.print(f"[red]{error.code}:[/red] {error}")
    else:
        console.print(f"[red]ERROR:[/red] {error}")
    raise typer.Exit(code=2)


def _print_payload(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return
    for key, value in payload.items():
        console.print(f"[bold]{key}[/bold]: {value}")


@app.command()
def version(
    as_json: bool = typer.Option(False, "--json", help="Print JSON output."),
) -> None:
    """Display application version."""

    _print_payload(
        {"name": "Hermes Capital", "version": __version__, "display_version": DISPLAY_VERSION},
        as_json,
    )


@app.command()
def doctor(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(False, "--json", help="Print JSON output."),
) -> None:
    """Run a non-destructive local health check."""

    try:
        from hermes_capital.cli.doctor import collect_doctor_report

        report = collect_doctor_report(_root(project_root), environment)
    except Exception as exc:
        _fail(exc)
    if as_json:
        typer.echo(json.dumps(report.as_dict(), ensure_ascii=False, indent=2, default=str))
        raise typer.Exit(code=0 if report.status.value in {"READY", "NOT_INITIALIZED"} else 1)

    table = Table(title="Hermes Capital — Doctor")
    table.add_column("Check")
    table.add_column("Status")
    table.add_column("Message")
    for check in report.checks:
        table.add_row(check.name, check.status.value, check.message)
    console.print(table)
    console.print(f"Overall status: [bold]{report.status.value}[/bold]")
    if report.status.value == "ERROR":
        raise typer.Exit(code=1)


@app.command("init")
def init_command(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    confirm_experiment: bool = typer.Option(False, "--confirm-experiment"),
) -> None:
    """Initialize one explicit local environment and apply migrations."""

    try:
        from hermes_capital.cli.initialize import initialize_environment
        from hermes_capital.core.settings import load_project_settings

        settings = load_project_settings(_root(project_root), environment=environment)
        initialize_environment(settings, confirm_experiment=confirm_experiment)
    except Exception as exc:
        _fail(exc)
    console.print(f"[green]Initialized {settings.environment.value} environment.[/green]")
    console.print(f"Database: {settings.paths.capital_database}")


@config_app.command("validate")
def config_validate(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(False, "--json", help="Print JSON output."),
) -> None:
    """Validate YAML and allowlisted environment configuration."""

    try:
        from hermes_capital.cli.configuration import validate_configuration

        settings = validate_configuration(_root(project_root), environment)
    except Exception as exc:
        _fail(exc)
    _print_payload(
        {
            "status": "VALID",
            "environment": settings.environment.value,
            "fund_mode": settings.fund.fund.mode,
        },
        as_json,
    )


@config_app.command("show")
def config_show(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json", help="Print JSON output."),
) -> None:
    """Show the non-secret resolved configuration."""

    try:
        from hermes_capital.cli.configuration import public_configuration

        payload = public_configuration(_root(project_root), environment)
    except Exception as exc:
        _fail(exc)
    _print_payload(payload, as_json)


@db_app.command("status")
def db_status(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(False, "--json", help="Print JSON output."),
) -> None:
    """Inspect the database without creating or migrating it."""

    try:
        from hermes_capital.cli.database import database_status
        from hermes_capital.core.settings import load_project_settings

        settings = load_project_settings(_root(project_root), environment=environment)
        status = database_status(settings)
    except Exception as exc:
        _fail(exc)
    _print_payload(status.as_dict(), as_json)
    if status.error:
        raise typer.Exit(code=1)


@db_app.command("upgrade")
def db_upgrade(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    confirm_experiment: bool = typer.Option(False, "--confirm-experiment"),
) -> None:
    """Apply pending Alembic migrations explicitly."""

    try:
        from hermes_capital.cli.initialize import initialize_environment
        from hermes_capital.core.settings import load_project_settings

        settings = load_project_settings(_root(project_root), environment=environment)
        initialize_environment(settings, confirm_experiment=confirm_experiment)
    except Exception as exc:
        _fail(exc)
    console.print(f"[green]Database upgraded for {settings.environment.value}.[/green]")


def _ledger_context(
    experiment_id: str | None,
    fund_id: str | None,
    account_id: str | None,
) -> AccountingContext:
    if not experiment_id or not fund_id or not account_id:
        raise ValueError("--experiment-id, --fund-id and --account-id are required")
    return AccountingContext(
        experiment_id=ExperimentId(experiment_id),
        fund_id=FundId(fund_id),
        account_id=AccountId(account_id),
        experiment_name="Explicit ledger context",
        fund_name="Explicit synthetic fund",
        account_name="Explicit portfolio account",
    )


def _ledger_service(project_root: Path, environment: str | None) -> tuple[LedgerService, Any]:
    from hermes_capital.core.settings import load_project_settings

    settings = load_project_settings(project_root, environment=environment)
    engine = create_sqlite_engine(settings.paths.capital_database)
    return LedgerService(engine, FrozenClock(datetime(2026, 1, 2, 15, tzinfo=UTC))), engine


def _ledger_output(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return
    for key, value in payload.items():
        console.print(f"[bold]{key}[/bold]: {value}")


@ledger_app.command("status")
def ledger_status(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(False, "--json", help="Print JSON output."),
) -> None:
    """Inspect whether the M03 ledger schema is initialized, without mutating it."""

    try:
        from hermes_capital.core.settings import load_project_settings

        root = _root(project_root)
        settings = load_project_settings(root, environment=environment)
        status = inspect_database(root, settings.paths.capital_database)
        ready = (
            status.current_revision
            in {"0002_accounting", "0003_broker", "0004_valuation", "0005_corporate_actions"}
            and status.current_revision == status.head_revision
            and status.error is None
        )
        _ledger_output(
            {
                "status": "READY" if ready else "NOT_INITIALIZED",
                "database": status.as_dict(),
                "ledger_revision": status.current_revision if ready else None,
            },
            as_json,
        )
    except Exception as exc:
        _fail(exc)


@ledger_app.command("accounts")
def ledger_accounts(
    fund_id: str = typer.Option(..., "--fund-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """List the configured chart of accounts for one explicit fund."""

    engine = None
    try:
        service, engine = _ledger_service(_root(project_root), environment)
        _ledger_output({"fund_id": fund_id, "accounts": service.accounts(fund_id)}, as_json)
    except Exception as exc:
        _fail(exc)
    finally:
        if engine is not None:
            engine.dispose()


@ledger_app.command("trial-balance")
def ledger_trial_balance(
    fund_id: str = typer.Option(..., "--fund-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Replay and display the accounting trial balance."""

    engine = None
    try:
        service, engine = _ledger_service(_root(project_root), environment)
        projection = service.replay(fund_id)
        debit = sum((line.debit for line in projection.trial_balance), Decimal("0"))
        credit = sum((line.credit for line in projection.trial_balance), Decimal("0"))
        _ledger_output(
            {
                "fund_id": fund_id,
                "ledger_revision": projection.ledger_revision,
                "total_debit": str(debit),
                "total_credit": str(credit),
                "balanced": debit == credit,
                "lines": [line.to_dict() for line in projection.trial_balance],
            },
            as_json,
        )
    except Exception as exc:
        _fail(exc)
    finally:
        if engine is not None:
            engine.dispose()


@ledger_app.command("reconcile")
def ledger_reconcile(
    fund_id: str = typer.Option(..., "--fund-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Run read-only ledger reconciliation."""

    engine = None
    try:
        service, engine = _ledger_service(_root(project_root), environment)
        report = service.reconcile(fund_id)
        _ledger_output(report.to_dict(), as_json)
        if report.status.value == "FAIL":
            raise typer.Exit(code=1)
    except typer.Exit:
        raise
    except Exception as exc:
        _fail(exc)
    finally:
        if engine is not None:
            engine.dispose()


@ledger_app.command("verify")
def ledger_verify(
    fund_id: str = typer.Option(..., "--fund-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Verify that replay and trial-balance checks pass."""

    ledger_reconcile(fund_id, project_root, environment, as_json)


@ledger_app.command("replay")
def ledger_replay(
    fund_id: str = typer.Option(..., "--fund-id"),
    upto_sequence: int | None = typer.Option(None, "--upto-sequence", min=1),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Rebuild a deterministic projection up to an optional ledger sequence."""

    engine = None
    try:
        service, engine = _ledger_service(_root(project_root), environment)
        _ledger_output(service.replay(fund_id, upto_sequence).to_dict(), as_json)
    except Exception as exc:
        _fail(exc)
    finally:
        if engine is not None:
            engine.dispose()


@ledger_app.command("reservations")
def ledger_reservations(
    fund_id: str = typer.Option(..., "--fund-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """List authoritative cash and position reservation events."""

    engine = None
    try:
        service, engine = _ledger_service(_root(project_root), environment)
        _ledger_output(service.reservation_events(fund_id), as_json)
    except Exception as exc:
        _fail(exc)
    finally:
        if engine is not None:
            engine.dispose()


@ledger_app.command("history")
def ledger_history(
    fund_id: str = typer.Option(..., "--fund-id"),
    upto_sequence: int | None = typer.Option(None, "--upto-sequence", min=1),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """List immutable posted journal headers in ledger sequence order."""

    engine = None
    try:
        service, engine = _ledger_service(_root(project_root), environment)
        _ledger_output(
            {"fund_id": fund_id, "transactions": service.transactions(fund_id, upto_sequence)},
            as_json,
        )
    except Exception as exc:
        _fail(exc)
    finally:
        if engine is not None:
            engine.dispose()


@ledger_app.command("backup")
def ledger_backup(
    target: Path = typer.Option(..., "--target", file_okay=False, dir_okay=False),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Create a non-destructive SQLite backup at an explicit target path."""

    try:
        from hermes_capital.core.settings import load_project_settings

        settings = load_project_settings(_root(project_root), environment=environment)
        _ledger_output(backup_database(settings.paths.capital_database, target).to_dict(), as_json)
    except Exception as exc:
        _fail(exc)


@ledger_app.command("demo")
def ledger_demo(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    as_json: bool = typer.Option(True, "--json/--no-json"),
    output: Path | None = typer.Option(None, "--output", file_okay=True, dir_okay=False),
) -> None:
    """Run a reproducible synthetic ledger in an isolated temporary database."""

    now = datetime(2026, 1, 2, 15, tzinfo=UTC)
    context = AccountingContext(
        experiment_id=ExperimentId("EXPERIMENT-00000000-0000-4000-8000-000000000003"),
        fund_id=FundId("FUND-00000000-0000-4000-8000-000000000003"),
        account_id=AccountId("ACCOUNT-00000000-0000-4000-8000-000000000003"),
        experiment_name="M03 synthetic demonstration",
        fund_name="M03 synthetic fund",
        account_name="M03 synthetic cash account",
    )
    try:
        with tempfile.TemporaryDirectory(prefix="hermes-capital-m03-demo-") as directory:
            database_path = Path(directory) / "demo.sqlite3"
            root = _root(project_root)
            upgrade_database(root, database_path)
            engine = create_sqlite_engine(database_path)
            try:
                service = LedgerService(engine, FrozenClock(now))
                service.register_context(context, created_at=now)
                initial = service.post_initial_capital(
                    InitialCapitalCommand(
                        context, Money(Decimal("10000.00"), "EUR"), now, "demo-initial"
                    )
                )
                reservation = service.create_cash_reservation(
                    CreateCashReservationCommand(
                        context,
                        Money(Decimal("1300.00"), "EUR"),
                        now,
                        "demo-reservation",
                        "demo-cash-reservation",
                        reservation_id="RESERVATION-00000000-0000-4000-8000-000000000003",
                    )
                )
                acquisition = service.apply_acquisition(
                    AcquisitionCommand(
                        context,
                        "demo-execution-acquisition",
                        "INSTRUMENT-00000000-0000-4000-8000-000000000003",
                        "LISTING-00000000-0000-4000-8000-000000000003",
                        "EQUITY",
                        Quantity.from_value("5"),
                        Money(Decimal("250.00"), "EUR"),
                        Money(Decimal("1250.00"), "EUR"),
                        Money(Decimal("1.25"), "EUR"),
                        now,
                        "demo-acquisition",
                        "demo-acquisition-source",
                        reservation_id=reservation.result_reference,
                    )
                )
                service.adjust_cash_reservation(
                    AdjustCashReservationCommand(
                        context,
                        reservation.result_reference,
                        Money(Decimal("48.75"), "EUR"),
                        "RELEASE",
                        now,
                        "demo-release",
                        "demo-cash-release",
                    )
                )
                disposal = service.apply_disposal(
                    DisposalCommand(
                        context,
                        "demo-execution-disposal",
                        "INSTRUMENT-00000000-0000-4000-8000-000000000003",
                        "LISTING-00000000-0000-4000-8000-000000000003",
                        "EQUITY",
                        Quantity.from_value("2"),
                        Money(Decimal("300.00"), "EUR"),
                        Money(Decimal("600.00"), "EUR"),
                        Money(Decimal("0.60"), "EUR"),
                        now,
                        "demo-disposal",
                        "demo-disposal-source",
                    )
                )
                projection = service.replay(str(context.fund_id))
                report = service.reconcile(str(context.fund_id))
                payload = {
                    "mode": "DEMO / SYNTHETIC / OFFLINE",
                    "database_isolated": True,
                    "initial_capital": initial.to_dict(),
                    "reservation": reservation.to_dict(),
                    "acquisition": acquisition.to_dict(),
                    "disposal": disposal.to_dict(),
                    "projection": projection.to_dict(),
                    "reconciliation": report.to_dict(),
                }
            finally:
                engine.dispose()
        if output is not None:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n",
                encoding="utf-8",
            )
        _ledger_output(payload, as_json)
    except Exception as exc:
        _fail(exc)


def _valuation_demo_payload(scenario: str) -> dict[str, Any]:
    """Build one deterministic in-memory valuation scenario."""

    from hermes_capital.domain.common.identifiers import ListingId
    from hermes_capital.domain.common.provenance import DataQuality, Provenance
    from hermes_capital.domain.common.quantities import Quantity
    from hermes_capital.domain.instruments import Price, PriceType, QuoteUnit
    from hermes_capital.domain.valuation import (
        AccountingSnapshot,
        CashSnapshot,
        FxObservation,
        PositionSnapshotInput,
        ValuationQuery,
    )
    from hermes_capital.services.valuation import ValuationService

    now = datetime(2026, 1, 2, 16, tzinfo=UTC)
    normalized_scenario = scenario.strip().lower()
    if normalized_scenario not in {"cash-only", "multi-asset", "missing-data", "fx-loss"}:
        raise ValueError("Scenario must be cash-only, multi-asset, missing-data or fx-loss")

    def provenance(reference: str, observed: datetime = now) -> Any:
        return Provenance(
            "synthetic.cli.m05",
            observed,
            observed,
            reference=reference,
            quality=DataQuality.FRESH,
        )

    def reference_accounting() -> AccountingSnapshot:
        return AccountingSnapshot(
            "EXPERIMENT-M05-CLI",
            "FUND-M05-CLI",
            1,
            "EUR",
            Money(Decimal("10000"), "EUR"),
            cash=(
                CashSnapshot(
                    "ACCOUNT-M05-CLI",
                    "EUR",
                    Money(Decimal("2175"), "EUR"),
                    Money.zero("EUR"),
                ),
            ),
            positions=(
                PositionSnapshotInput(
                    "POSITION-M05-CLI-EQUITY",
                    "ACCOUNT-M05-CLI",
                    "INSTRUMENT-M05-CLI-EQUITY",
                    "LISTING-M05-CLI-EQUITY",
                    Quantity.from_value("10"),
                    Quantity.zero(),
                    Money(Decimal("5000"), "EUR"),
                    "EUR",
                    "EQUITY",
                    "EQUITIES",
                ),
                PositionSnapshotInput(
                    "POSITION-M05-CLI-ETF",
                    "ACCOUNT-M05-CLI",
                    "INSTRUMENT-M05-CLI-ETF",
                    "LISTING-M05-CLI-ETF",
                    Quantity.from_value("10"),
                    Quantity.zero(),
                    Money(Decimal("2800"), "EUR"),
                    "EUR",
                    "ETF",
                    "EQUITIES",
                ),
            ),
            realized_gain=Money.zero("EUR"),
            realized_loss=Money.zero("EUR"),
            expenses=Money(Decimal("25"), "EUR"),
        )

    if normalized_scenario == "cash-only":
        accounting = AccountingSnapshot(
            "EXPERIMENT-M05-CLI",
            "FUND-M05-CLI",
            1,
            "EUR",
            Money(Decimal("10000"), "EUR"),
            cash=(
                CashSnapshot(
                    "ACCOUNT-M05-CLI",
                    "EUR",
                    Money(Decimal("10000"), "EUR"),
                    Money.zero("EUR"),
                ),
            ),
            realized_gain=Money.zero("EUR"),
            realized_loss=Money.zero("EUR"),
            expenses=Money.zero("EUR"),
        )
        prices: tuple[Price, ...] = ()
        fx: tuple[FxObservation, ...] = ()
    elif normalized_scenario == "fx-loss":
        accounting = AccountingSnapshot(
            "EXPERIMENT-M05-CLI",
            "FUND-M05-CLI",
            1,
            "EUR",
            Money(Decimal("10000"), "EUR"),
            cash=(
                CashSnapshot(
                    "ACCOUNT-M05-CLI",
                    "USD",
                    Money(Decimal("1000"), "USD"),
                    Money.zero("USD"),
                ),
            ),
            positions=(
                PositionSnapshotInput(
                    "POSITION-M05-CLI-FX",
                    "ACCOUNT-M05-CLI",
                    "INSTRUMENT-M05-CLI-FX",
                    "LISTING-M05-CLI-FX",
                    Quantity.from_value("10"),
                    Quantity.zero(),
                    Money(Decimal("9000"), "EUR"),
                    "EUR",
                    "EQUITY",
                    "EQUITIES",
                ),
            ),
            realized_gain=Money.zero("EUR"),
            realized_loss=Money.zero("EUR"),
            expenses=Money.zero("EUR"),
        )
        prices = (
            Price(
                ListingId("LISTING-M05-CLI-FX"),
                Decimal("850"),
                QuoteUnit.standard("EUR"),
                now,
                now,
                provenance("price-fx-loss"),
                PriceType.CLOSE,
            ),
        )
        fx = (
            FxObservation(
                "EUR",
                "USD",
                Decimal("1.10"),
                now,
                now,
                "synthetic.cli.m05.fx",
                reference="fx-eur-usd",
            ),
        )
    else:
        accounting = reference_accounting()
        prices = (
            Price(
                ListingId("LISTING-M05-CLI-EQUITY"),
                Decimal("550"),
                QuoteUnit.standard("EUR"),
                now,
                now,
                provenance("price-equity"),
                PriceType.CLOSE,
            ),
            Price(
                ListingId("LISTING-M05-CLI-ETF"),
                Decimal("283"),
                QuoteUnit.standard("EUR"),
                now,
                now,
                provenance("price-etf"),
                PriceType.CLOSE,
            ),
        )
        if normalized_scenario == "missing-data":
            prices = prices[:1]
        fx = ()

    query = ValuationQuery(
        f"REQ-M05-CLI-{normalized_scenario}",
        accounting.experiment_id,
        accounting.fund_id,
        now,
        now,
        now,
    )
    result = ValuationService().value(query, accounting, prices, fx)
    return {
        "mode": "DEMO / SYNTHETIC / OFFLINE",
        "database_isolated": True,
        "scenario": normalized_scenario,
        "valuation": result.to_dict(),
    }


@valuation_app.command("demo")
def valuation_demo(
    scenario: str = typer.Option("multi-asset", "--scenario"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
    output: Path | None = typer.Option(None, "--output", file_okay=True, dir_okay=False),
) -> None:
    """Run an isolated deterministic valuation scenario without a database write."""

    try:
        payload = _valuation_demo_payload(scenario)
        if output is not None:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\\n",
                encoding="utf-8",
            )
        _ledger_output(payload, as_json)
    except Exception as exc:
        _fail(exc)


@valuation_app.command("reconcile")
def valuation_reconcile(
    fund_id: str = typer.Option(..., "--fund-id"),
    upto_revision: int | None = typer.Option(None, "--upto-revision", min=0),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Read one coherent M03 revision for a valuation boundary."""

    engine = None
    try:
        from hermes_capital.services.valuation import M03AccountingSnapshotAdapter

        ledger, engine = _ledger_service(_root(project_root), environment)
        snapshot = M03AccountingSnapshotAdapter().snapshot(
            ledger, fund_id, upto_revision=upto_revision
        )
        _ledger_output(
            {
                "mode": "READ_ONLY / M03_REVISION / OFFLINE",
                "snapshot": snapshot.to_dict(),
            },
            as_json,
        )
        if not snapshot.integrity_ok:
            raise typer.Exit(code=1)
    except typer.Exit:
        raise
    except Exception as exc:
        _fail(exc)
    finally:
        if engine is not None:
            engine.dispose()


@corporate_actions_app.command("status")
def corporate_actions_status(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(False, "--json", help="Print JSON output."),
) -> None:
    """Inspect whether the M07 schema is migrated without mutating it."""

    try:
        from hermes_capital.core.settings import load_project_settings

        root = _root(project_root)
        settings = load_project_settings(root, environment=environment)
        status = inspect_database(root, settings.paths.capital_database)
        ready = (
            status.current_revision == "0005_corporate_actions"
            and status.current_revision == status.head_revision
            and status.error is None
        )
        _ledger_output(
            {"status": "READY" if ready else "NOT_INITIALIZED", "database": status.as_dict()},
            as_json,
        )
    except Exception as exc:
        _fail(exc)


@corporate_actions_app.command("actions")
def corporate_actions_actions(
    instrument_id: str | None = typer.Option(None, "--instrument-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """List current M07 action revisions."""

    engine = None
    try:
        from hermes_capital.services.corporate_actions import CorporateActionService

        ledger, engine = _ledger_service(_root(project_root), environment)
        service = CorporateActionService(ledger, FrozenClock(datetime(2026, 1, 2, tzinfo=UTC)))
        _ledger_output({"actions": service.actions(instrument_id=instrument_id)}, as_json)
    except Exception as exc:
        _fail(exc)
    finally:
        if engine is not None:
            engine.dispose()


@corporate_actions_app.command("entitlements")
def corporate_actions_entitlements(
    fund_id: str = typer.Option(..., "--fund-id"),
    account_id: str | None = typer.Option(None, "--account-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """List historical M07 entitlements for one explicit fund."""

    engine = None
    try:
        from hermes_capital.services.corporate_actions import CorporateActionService

        ledger, engine = _ledger_service(_root(project_root), environment)
        service = CorporateActionService(ledger, FrozenClock(datetime(2026, 1, 2, tzinfo=UTC)))
        _ledger_output(
            {"fund_id": fund_id, "entitlements": service.entitlements(fund_id, account_id)},
            as_json,
        )
    except Exception as exc:
        _fail(exc)
    finally:
        if engine is not None:
            engine.dispose()


@corporate_actions_app.command("reconcile")
def corporate_actions_reconcile(
    fund_id: str = typer.Option(..., "--fund-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Run read-only M07 and M03 reconciliation."""

    engine = None
    try:
        from hermes_capital.services.corporate_actions import CorporateActionService

        ledger, engine = _ledger_service(_root(project_root), environment)
        service = CorporateActionService(ledger, FrozenClock(datetime(2026, 1, 2, tzinfo=UTC)))
        report = service.reconcile(fund_id)
        _ledger_output(report.to_dict(), as_json)
        if report.status == "FAIL":
            raise typer.Exit(code=1)
    except typer.Exit:
        raise
    except Exception as exc:
        _fail(exc)
    finally:
        if engine is not None:
            engine.dispose()


@corporate_actions_app.command("demo")
def corporate_actions_demo(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    as_json: bool = typer.Option(False, "--json", help="Print JSON output."),
) -> None:
    """Run the offline M07 dividend, payment and split scenario."""

    try:
        from hermes_capital.cli.corporate_action_scenarios import run_m07_demo

        _ledger_output(run_m07_demo(_root(project_root)), as_json)
    except Exception as exc:
        _fail(exc)


@broker_app.command("demo")
def broker_demo(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    as_json: bool = typer.Option(True, "--json/--no-json"),
    output: Path | None = typer.Option(None, "--output", file_okay=True, dir_okay=False),
) -> None:
    """Run an isolated synthetic PAPER order through M03 and reconcile both layers."""

    now = datetime(2026, 1, 2, 15, tzinfo=UTC)
    context = AccountingContext(
        experiment_id=ExperimentId("EXPERIMENT-00000000-0000-4000-8000-000000000004"),
        fund_id=FundId("FUND-00000000-0000-4000-8000-000000000004"),
        account_id=AccountId("ACCOUNT-00000000-0000-4000-8000-000000000004"),
        experiment_name="M04 synthetic broker demonstration",
        fund_name="M04 synthetic paper fund",
        account_name="M04 synthetic cash account",
    )
    try:
        with tempfile.TemporaryDirectory(prefix="hermes-capital-m04-demo-") as directory:
            database_path = Path(directory) / "broker-demo.sqlite3"
            root = _root(project_root)
            upgrade_database(root, database_path)
            engine = create_sqlite_engine(database_path)
            try:
                clock = FrozenClock(now)
                ledger = LedgerService(engine, clock)
                ledger.register_context(context, created_at=now)
                ledger.post_initial_capital(
                    InitialCapitalCommand(
                        context, Money(Decimal("10000.00"), "EUR"), now, "m04-demo-initial"
                    )
                )
                broker = BrokerService(ledger, clock)
                broker_context = BrokerContext(context)
                listing = ListingRule(
                    "LISTING-M04-DEMO",
                    "INSTRUMENT-M04-DEMO",
                    "EQUITY",
                    "EUR",
                    quantity_step=Decimal("1"),
                    minimum_quantity=Decimal("1"),
                    tick_size=Decimal("0.01"),
                    fractional_allowed=False,
                )
                market_session = MarketSession(
                    "SESSION-M04-DEMO",
                    now - timedelta(hours=1),
                    now + timedelta(hours=2),
                    "UTC",
                )
                broker.register_listing(listing)
                broker.register_session(market_session)
                intent = OrderIntent(
                    intent_id="INTENT-M04-DEMO",
                    experiment_id=str(context.experiment_id),
                    fund_id=str(context.fund_id),
                    account_id=str(context.account_id),
                    instrument_id=listing.instrument_id,
                    listing_id=listing.listing_id,
                    side=OrderSide.BUY,
                    order_type=OrderType.MARKET,
                    quantity=Quantity.from_value("5"),
                    settlement_currency="EUR",
                    session_id=market_session.session_id,
                    reservation_price=Money(Decimal("250.00"), "EUR"),
                    decision_at=now,
                    requested_at=now,
                    idempotency_key="m04-demo-submit",
                )
                submitted = broker.submit_order(SubmitOrderCommand(broker_context, intent, listing))
                clock.advance(timedelta(seconds=30))
                observation = MarketObservation(
                    observation_id="OBSERVATION-M04-DEMO",
                    instrument_id=listing.instrument_id,
                    listing_id=listing.listing_id,
                    source="synthetic.cli.m04.demo",
                    market_event_at=now + timedelta(seconds=1),
                    available_at=now + timedelta(seconds=1),
                    recorded_at=clock.now(),
                    quote_currency="EUR",
                    bid=Decimal("249.95"),
                    ask=Decimal("250.00"),
                    session=market_session,
                )
                filled = broker.process_observation(
                    ProcessObservationCommand(
                        broker_context,
                        submitted.order_id,
                        observation,
                    )
                )
                payload = {
                    "mode": "PAPER / SYNTHETIC / OFFLINE",
                    "database_isolated": True,
                    "authority": "M03_LEDGER_ONLY",
                    "submitted": submitted.to_dict(),
                    "filled": filled.to_dict(),
                    "projection": ledger.replay(str(context.fund_id)).to_dict(),
                    "broker_reconciliation": broker.reconcile(broker_context),
                    "ledger_reconciliation": ledger.reconcile(str(context.fund_id)).to_dict(),
                }
            finally:
                engine.dispose()
        if output is not None:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n",
                encoding="utf-8",
            )
        _ledger_output(payload, as_json)
    except Exception as exc:
        _fail(exc)


def _market_instant(value: str | None, default: datetime) -> datetime:
    if value is None:
        return default
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Market timestamps must include a timezone, for example ...Z")
    return parsed.astimezone(UTC)


def _market_service(
    project_root: Path, environment: str | None, *, initialize: bool = True
) -> tuple[Any, Any]:
    from hermes_capital.core.settings import load_project_settings
    from hermes_capital.infrastructure.market_cache import MarketCache
    from hermes_capital.infrastructure.market_repositories.repository import MarketDataRepository
    from hermes_capital.providers import HttpTransportSettings, ProviderRegistry
    from hermes_capital.services.market_data import MarketDataService

    settings = load_project_settings(project_root, environment=environment)
    repository = MarketDataRepository(settings.paths.market_database, initialize=initialize)
    cache = MarketCache(settings.paths.market_database)
    market_config = settings.market_data
    transport_settings = HttpTransportSettings(
        allowed_hosts=frozenset({"configured.invalid"}),
        connect_timeout_seconds=market_config.request_timeout_seconds,
        read_timeout_seconds=market_config.request_timeout_seconds,
        max_response_bytes=market_config.max_response_bytes,
        max_redirects=market_config.max_redirects,
        max_attempts=market_config.max_retries + 1,
        min_request_interval_seconds=market_config.min_request_interval_seconds,
        deduplication_seconds=market_config.deduplication_seconds,
        circuit_failure_threshold=market_config.circuit_failure_threshold,
        circuit_recovery_seconds=market_config.circuit_recovery_seconds,
    )
    registry = ProviderRegistry(
        network_enabled=settings.application.enable_network_providers,
        cache=cache,
        cache_ttl_seconds=market_config.cache_ttl_seconds,
        transport_settings=transport_settings,
    )
    return MarketDataService(repository, registry), settings


@market_db_app.command("status")
def market_db_status(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(False, "--json", help="Print JSON output."),
) -> None:
    """Inspect the independent market database without migrating it."""

    try:
        from hermes_capital.core.settings import load_project_settings
        from hermes_capital.infrastructure.market_database import inspect_market_database

        settings = load_project_settings(_root(project_root), environment=environment)
        payload = inspect_market_database(settings.paths.market_database).as_dict()
        _print_payload(payload, as_json)
    except Exception as exc:
        _fail(exc)


@market_db_app.command("upgrade")
def market_db_upgrade(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
) -> None:
    """Apply only M06 market migrations; capital.sqlite3 is untouched."""

    try:
        from hermes_capital.core.settings import load_project_settings
        from hermes_capital.infrastructure.market_database import upgrade_market_database

        settings = load_project_settings(_root(project_root), environment=environment)
        upgrade_market_database(settings.paths.market_database)
        console.print(f"[green]Market database upgraded.[/green] {settings.paths.market_database}")
    except Exception as exc:
        _fail(exc)


@market_app.command("status")
def market_status(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(False, "--json", help="Print JSON output."),
) -> None:
    """Show M06 mode, database isolation and provider catalog state."""

    try:
        from hermes_capital.core.settings import load_project_settings
        from hermes_capital.infrastructure.market_database import inspect_market_database
        from hermes_capital.infrastructure.market_repositories.repository import (
            MarketDataRepository,
        )
        from hermes_capital.providers import ProviderRegistry

        settings = load_project_settings(_root(project_root), environment=environment)
        database = inspect_market_database(settings.paths.market_database)
        payload: dict[str, Any] = {
            "status": "READY" if database.initialized else "NOT_INITIALIZED",
            "mode": "OFFLINE_FIRST",
            "network_enabled": settings.application.enable_network_providers,
            "capital_database": str(settings.paths.capital_database),
            "market_database": database.as_dict(),
            "providers": [
                provider.to_dict()
                for provider in ProviderRegistry(
                    network_enabled=settings.application.enable_network_providers
                ).all()
            ],
        }
        if database.initialized:
            payload["summary"] = MarketDataRepository(
                settings.paths.market_database, initialize=False
            ).summary()
        _print_payload(payload, as_json)
    except Exception as exc:
        _fail(exc)


@market_app.command("providers")
def market_providers(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """List offline, public and explicitly non-verified provider capabilities."""

    try:
        from hermes_capital.core.settings import load_project_settings
        from hermes_capital.providers import ProviderRegistry

        settings = load_project_settings(_root(project_root), environment=environment)
        registry = ProviderRegistry(network_enabled=settings.application.enable_network_providers)
        _print_payload({"providers": [provider.to_dict() for provider in registry.all()]}, as_json)
    except Exception as exc:
        _fail(exc)


@market_app.command("capabilities")
def market_capabilities(
    provider_id: str | None = typer.Option(None, "--provider"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Display provider capability declarations and their verification boundary."""

    try:
        from hermes_capital.core.settings import load_project_settings
        from hermes_capital.providers import ProviderRegistry

        settings = load_project_settings(_root(project_root), environment=environment)
        providers = ProviderRegistry(
            network_enabled=settings.application.enable_network_providers
        ).all()
        if provider_id is not None:
            providers = tuple(item for item in providers if item.provider_id == provider_id)
        _print_payload({"providers": [provider.to_dict() for provider in providers]}, as_json)
    except Exception as exc:
        _fail(exc)


@market_app.command("health")
def market_health(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Run provider health checks without network calls."""

    try:
        from hermes_capital.core.settings import load_project_settings
        from hermes_capital.providers import ProviderRegistry

        settings = load_project_settings(_root(project_root), environment=environment)
        registry = ProviderRegistry(network_enabled=settings.application.enable_network_providers)
        _print_payload(
            {"health": [item.to_dict() for item in registry.health(datetime.now(UTC))]},
            as_json,
        )
    except Exception as exc:
        _fail(exc)


@market_app.command("probe")
def market_probe(
    provider_id: str = typer.Option("kraken.public", "--provider"),
    symbol: str = typer.Option(..., "--symbol"),
    observation_type: str = typer.Option("CLOSE", "--type"),
    as_of: str | None = typer.Option(None, "--as-of"),
    confirm_network: bool = typer.Option(
        False,
        "--confirm-network",
        help="Authorize exactly one bounded public request for this invocation.",
    ),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Run one explicit public probe; never runs from health or a scheduler."""

    try:
        from hermes_capital.core.settings import load_project_settings

        root = _root(project_root)
        settings = load_project_settings(root, environment=environment)
        payload: dict[str, Any] = {
            "provider_id": provider_id,
            "symbol": symbol,
            "request_budget": 1,
            "credentials_used": False,
            "terms_verified": False,
            "live_verified": False,
            "network_enabled": settings.application.enable_network_providers,
        }
        if not confirm_network:
            payload.update(
                {
                    "status": "NOT_RUN",
                    "reason": "EXPLICIT_CONFIRMATION_REQUIRED",
                    "network_called": False,
                }
            )
            _print_payload(payload, as_json)
            raise typer.Exit(code=2)
        if not settings.application.enable_network_providers:
            payload.update(
                {
                    "status": "DISABLED",
                    "reason": "HC_ENABLE_NETWORK_PROVIDERS=true is required for this one-shot probe",
                    "network_called": False,
                }
            )
            _print_payload(payload, as_json)
            raise typer.Exit(code=2)
        if provider_id not in {
            "yahoo.finance",
            "kraken.public",
            "ecb.reference.fx",
            "frankfurter.reference.fx",
        }:
            raise ValueError("market probe accepts only a declared public provider")
        moment = _market_instant(as_of, datetime.now(UTC))
        request = _market_request(
            request_id=f"probe:{provider_id}:{symbol}",
            instrument_id=f"probe:{provider_id}:{symbol}",
            listing_id=f"probe:{provider_id}:{symbol}",
            provider_id=provider_id,
            observation_type=observation_type,
            as_of=moment,
            scope="RESEARCH",
            provider_symbol=symbol,
        )
        service, _ = _market_service(root, environment)
        result = service.acquire(request)
        health = service.providers.provider(provider_id).health(moment)
        payload.update(
            {
                "status": "LIVE_ATTEMPTED_NOT_VERIFIED",
                "network_called": True,
                "health": health.to_dict(),
                "result": result.to_dict(),
            }
        )
        _print_payload(payload, as_json)
        if result.status == "REJECTED":
            raise typer.Exit(code=1)
    except typer.Exit:
        raise
    except Exception as exc:
        _fail(exc)


@market_app.command("mappings")
def market_mappings(
    provider_id: str | None = typer.Option(None, "--provider"),
    instrument_id: str | None = typer.Option(None, "--instrument-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """List versioned provider mappings from market.sqlite3."""

    try:
        service, _ = _market_service(_root(project_root), environment)
        _print_payload(
            {
                "mappings": service.repository.provider_mappings(
                    provider_id=provider_id, instrument_id=instrument_id
                )
            },
            as_json,
        )
    except Exception as exc:
        _fail(exc)


@market_app.command("quality")
def market_quality(
    observation_id: str | None = typer.Option(None, "--observation-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Inspect quality and display/research/valuation/execution eligibility."""

    try:
        service, _ = _market_service(_root(project_root), environment, initialize=False)
        _print_payload({"quality": list(service.quality(observation_id=observation_id))}, as_json)
    except Exception as exc:
        _fail(exc)


@market_app.command("issues")
def market_issues(
    observation_id: str | None = typer.Option(None, "--observation-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """List explicit market-data issues and quarantines."""

    try:
        service, _ = _market_service(_root(project_root), environment, initialize=False)
        _print_payload(
            {"issues": list(service.repository.issues(observation_id=observation_id))}, as_json
        )
    except Exception as exc:
        _fail(exc)


def _market_request(
    *,
    request_id: str,
    instrument_id: str | None,
    listing_id: str | None,
    provider_id: str | None,
    observation_type: str,
    as_of: datetime,
    scope: str,
    provider_symbol: str | None = None,
) -> Any:
    from hermes_capital.domain.market_data import (
        EligibilityScope,
        MarketDataRequest,
        ObservationType,
    )

    return MarketDataRequest(
        request_id=request_id,
        instrument_id=instrument_id,
        listing_id=listing_id,
        provider_id=provider_id,
        observation_types=(ObservationType(observation_type),),
        valuation_as_of=as_of,
        knowledge_cutoff=as_of,
        scope=EligibilityScope(scope),
        provider_symbol=provider_symbol,
    )


@market_app.command("quote")
def market_quote(
    listing_id: str | None = typer.Option(None, "--listing-id"),
    instrument_id: str | None = typer.Option(None, "--instrument-id"),
    provider_id: str = typer.Option("synthetic.m06", "--provider"),
    observation_type: str = typer.Option("CLOSE", "--type"),
    as_of: str | None = typer.Option(None, "--as-of"),
    acquire: bool = typer.Option(False, "--acquire"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Select one admissible quote; acquisition is opt-in and remains offline by default."""

    try:
        moment = _market_instant(as_of, datetime(2026, 1, 2, 16, tzinfo=UTC))
        request = _market_request(
            request_id=f"quote:{listing_id or instrument_id}",
            instrument_id=instrument_id,
            listing_id=listing_id,
            provider_id=provider_id,
            observation_type=observation_type,
            as_of=moment,
            scope="RESEARCH",
        )
        service, _ = _market_service(_root(project_root), environment)
        result = service.acquire(request) if acquire else None
        selection = service.select(request)
        _print_payload(
            {
                "acquisition": None if result is None else result.to_dict(),
                "selection": selection.to_dict(),
            },
            as_json,
        )
        if not selection.eligible:
            raise typer.Exit(code=1)
    except typer.Exit:
        raise
    except Exception as exc:
        _fail(exc)


@market_app.command("history")
def market_history(
    listing_id: str | None = typer.Option(None, "--listing-id"),
    instrument_id: str | None = typer.Option(None, "--instrument-id"),
    start: str | None = typer.Option(None, "--start"),
    end: str | None = typer.Option(None, "--end"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Read normalized local history without performing acquisition."""

    try:
        service, _ = _market_service(_root(project_root), environment, initialize=False)
        observations = service.repository.observations(
            instrument_id=instrument_id,
            listing_id=listing_id,
            start_at=None if start is None else _market_instant(start, datetime.now(UTC)),
            end_at=None if end is None else _market_instant(end, datetime.now(UTC)),
        )
        _print_payload({"observations": [item.to_dict() for item in observations]}, as_json)
    except Exception as exc:
        _fail(exc)


@market_app.command("fx")
def market_fx(
    base_currency: str = typer.Option(..., "--base"),
    quote_currency: str = typer.Option(..., "--quote"),
    instrument_id: str | None = typer.Option(None, "--instrument-id"),
    listing_id: str | None = typer.Option(None, "--listing-id"),
    acquire: bool = typer.Option(False, "--acquire"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Select a direct/inverse FX observation without constructing a cross-rate."""

    try:
        moment = datetime(2026, 1, 2, 16, tzinfo=UTC)
        request = _market_request(
            request_id=f"fx:{base_currency.upper()}/{quote_currency.upper()}",
            instrument_id=instrument_id,
            listing_id=listing_id or f"FX-{base_currency.upper()}-{quote_currency.upper()}",
            provider_id="synthetic.m06",
            observation_type="FX_REFERENCE",
            as_of=moment,
            scope="VALUATION",
        )
        service, _ = _market_service(_root(project_root), environment)
        result = service.acquire(request) if acquire else None
        selection = service.select_fx(request, base_currency, quote_currency)
        _print_payload(
            {
                "acquisition": None if result is None else result.to_dict(),
                "selection": selection.to_dict(),
            },
            as_json,
        )
        if not selection.eligible:
            raise typer.Exit(code=1)
    except typer.Exit:
        raise
    except Exception as exc:
        _fail(exc)


@market_app.command("calendar")
def market_calendar(
    venue_id: str = typer.Option("XPAR", "--venue"),
    start: str | None = typer.Option(None, "--start"),
    end: str | None = typer.Option(None, "--end"),
    source: str = typer.Option("auto", "--source", help="auto, library or local"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Generate a calendar with an explicit synthetic/library qualification."""

    try:
        from hermes_capital.providers.calendars import calendar_for

        beginning = _market_instant(start, datetime(2026, 1, 1, tzinfo=UTC))
        ending = _market_instant(end, datetime(2026, 1, 10, tzinfo=UTC))
        calendar = calendar_for(venue_id, start=beginning, end=ending, source=source)
        if calendar.source.startswith("exchange_calendars:"):
            qualification = "LIBRARY_REPRODUCIBLE_NOT_OFFICIAL_EXCHANGE_ATTESTATION"
        elif calendar.source.startswith("local.deterministic.crypto"):
            qualification = "SYNTHETIC_CONTINUOUS_APPROXIMATION"
        elif calendar.source.startswith("local.deterministic"):
            qualification = "LOCAL_WEEKDAY_APPROXIMATION_NOT_BROKER_AUTHORIZATION"
        else:
            qualification = "UNKNOWN_VENUE_NOT_QUALIFIED"
        _print_payload(
            {
                "calendar": calendar.to_dict(),
                "qualification": qualification,
                "broker_execution_allowed": False,
            },
            as_json,
        )
    except Exception as exc:
        _fail(exc)


@market_app.command("refresh")
def market_refresh(
    listing_id: str | None = typer.Option(None, "--listing-id"),
    instrument_id: str | None = typer.Option(None, "--instrument-id"),
    provider_id: str = typer.Option("synthetic.m06", "--provider"),
    dry_run: bool = typer.Option(True, "--dry-run/--run"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Plan or run one bounded refresh; no scheduler is created."""

    try:
        moment = datetime(2026, 1, 2, 16, tzinfo=UTC)
        request = _market_request(
            request_id=f"refresh:{listing_id or instrument_id}",
            instrument_id=instrument_id,
            listing_id=listing_id,
            provider_id=provider_id,
            observation_type="CLOSE",
            as_of=moment,
            scope="RESEARCH",
        )
        service, _ = _market_service(_root(project_root), environment)
        _print_payload(service.refresh((request,), dry_run=dry_run), as_json)
    except Exception as exc:
        _fail(exc)


@market_app.command("reconcile")
def market_reconcile(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
) -> None:
    """Reconcile only the independent M06 store."""

    try:
        service, _ = _market_service(_root(project_root), environment, initialize=False)
        report = service.reconcile()
        _print_payload(report.to_dict(), as_json)
        if report.status != "PASS":
            raise typer.Exit(code=1)
    except typer.Exit:
        raise
    except Exception as exc:
        _fail(exc)


def _market_demo_payload() -> dict[str, Any]:
    """Run the mandatory M06 -> M05 synthetic reference path in a temp DB."""

    from hermes_capital.domain.common.quantities import Quantity
    from hermes_capital.domain.market_data import (
        EligibilityScope,
        MarketDataRequest,
        ObservationType,
    )
    from hermes_capital.domain.valuation import (
        AccountingSnapshot,
        CashSnapshot,
        PositionSnapshotInput,
        ValuationQuery,
    )
    from hermes_capital.infrastructure.market_repositories.repository import MarketDataRepository
    from hermes_capital.providers.synthetic import SyntheticMarketProvider
    from hermes_capital.services.market_data import M05MarketDataAdapter, MarketDataService
    from hermes_capital.services.valuation import ValuationService

    now = datetime(2026, 1, 2, 16, tzinfo=UTC)
    provider = SyntheticMarketProvider()
    with tempfile.TemporaryDirectory(prefix="hermes-capital-m06-demo-") as directory:
        repository = MarketDataRepository(Path(directory) / "market.sqlite3")
        service = MarketDataService(repository, now=now)
        service.register_provider_catalog()
        equity = provider.fixture_price(
            observation_id="m06-equity",
            instrument_id="INSTRUMENT-M05-CLI-EQUITY",
            listing_id="LISTING-M05-CLI-EQUITY",
            value="550",
        )
        etf = provider.fixture_price(
            observation_id="m06-etf",
            instrument_id="INSTRUMENT-M05-CLI-ETF",
            listing_id="LISTING-M05-CLI-ETF",
            value="283",
        )
        service.ingest((equity, etf), provider_id=provider.provider.provider_id)
        selections = tuple(
            service.select(
                MarketDataRequest(
                    request_id=f"m06-m05:{item.observation_id}",
                    listing_id=item.listing_id,
                    observation_types=(ObservationType.CLOSE,),
                    valuation_as_of=now,
                    knowledge_cutoff=now,
                    scope=EligibilityScope.VALUATION,
                )
            )
            for item in (equity, etf)
        )
        adapter = M05MarketDataAdapter()
        prices = tuple(adapter.price(item) for item in selections)
        accounting = AccountingSnapshot(
            "EXPERIMENT-M05-CLI",
            "FUND-M05-CLI",
            1,
            "EUR",
            Money(Decimal("10000"), "EUR"),
            cash=(
                CashSnapshot(
                    "ACCOUNT-M05-CLI", "EUR", Money(Decimal("2175"), "EUR"), Money.zero("EUR")
                ),
            ),
            positions=(
                PositionSnapshotInput(
                    "POSITION-M05-CLI-EQUITY",
                    "ACCOUNT-M05-CLI",
                    "INSTRUMENT-M05-CLI-EQUITY",
                    "LISTING-M05-CLI-EQUITY",
                    Quantity.from_value("10"),
                    Quantity.zero(),
                    Money(Decimal("5000"), "EUR"),
                    "EUR",
                    "EQUITY",
                    "EQUITIES",
                ),
                PositionSnapshotInput(
                    "POSITION-M05-CLI-ETF",
                    "ACCOUNT-M05-CLI",
                    "INSTRUMENT-M05-CLI-ETF",
                    "LISTING-M05-CLI-ETF",
                    Quantity.from_value("10"),
                    Quantity.zero(),
                    Money(Decimal("2800"), "EUR"),
                    "EUR",
                    "ETF",
                    "EQUITIES",
                ),
            ),
            expenses=Money(Decimal("25"), "EUR"),
        )
        result = ValuationService().value(
            ValuationQuery(
                "REQ-M06-M05", accounting.experiment_id, accounting.fund_id, now, now, now
            ),
            accounting,
            prices,
        )
        return {
            "mode": "M06 -> market.sqlite3 -> M05 / SYNTHETIC / OFFLINE",
            "database_isolated": True,
            "m06": {
                "ingested": [item.observation_id for item in (equity, etf)],
                "selections": [item.to_dict() for item in selections],
            },
            "m05": {
                "status": result.status.value,
                "nav": None if result.nav is None else result.nav.to_dict(),
                "economic_result": None
                if result.total_result is None
                else result.total_result.to_dict(),
                "simple_return": None
                if result.simple_return is None
                else str(result.simple_return),
            },
            "invariants": {
                "capital_database_written": False,
                "m03_mutated": False,
                "m04_mutated": False,
                "network_called": False,
            },
        }


@market_app.command("demo")
def market_demo(
    scenario: str = typer.Option("reference", "--scenario"),
    as_json: bool = typer.Option(True, "--json/--no-json"),
    output: Path | None = typer.Option(None, "--output", file_okay=True, dir_okay=False),
) -> None:
    """Run one isolated, offline M06.1 readiness scenario."""

    try:
        from hermes_capital.cli.market_scenarios import run_scenario

        payload = run_scenario(scenario)
        if output is not None:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n",
                encoding="utf-8",
            )
        _print_payload(payload, as_json)
    except Exception as exc:
        _fail(exc)


if __name__ == "__main__":
    app()
