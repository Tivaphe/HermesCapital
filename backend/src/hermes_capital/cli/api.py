"""CLI management commands for the authenticated local Financial Core API."""

# ruff: noqa: B008

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import typer
import uvicorn
from sqlalchemy import Engine

from hermes_capital.api.application import create_app
from hermes_capital.api.security.models import PrincipalRole
from hermes_capital.api.security.service import SecurityService
from hermes_capital.core.clock import SystemClock
from hermes_capital.core.paths import find_project_root
from hermes_capital.core.settings import ProjectSettings, load_project_settings
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.health import inspect_database
from hermes_capital.infrastructure.market_database.migrations import inspect_market_database
from hermes_capital.version import DISPLAY_VERSION

api_app = typer.Typer(help="Run and inspect the authenticated local Financial Core API.")
principal_app = typer.Typer(help="Explicitly provision and revoke local API principals.")
api_app.add_typer(principal_app, name="principal")


def _root(value: Path | None) -> Path:
    return value.expanduser().resolve() if value is not None else find_project_root()


def _settings(project_root: Path | None, environment: str | None) -> ProjectSettings:
    return load_project_settings(_root(project_root), environment=environment)


def _security_engine(settings: ProjectSettings) -> Engine:
    """Open the existing capital database only after the explicit API schema check."""

    status = inspect_database(settings.project_root, settings.paths.capital_database)
    if status.current_revision != status.head_revision:
        raise typer.BadParameter(
            "The API schema is not at head; run the explicit database upgrade first."
        )
    return create_sqlite_engine(settings.paths.capital_database)


def _emit(payload: dict[str, Any], as_json: bool = True) -> None:
    if as_json:
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    else:
        for key, value in payload.items():
            typer.echo(f"{key}: {value}")


@api_app.command("status")
def api_status(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Inspect API readiness without migrating or creating databases."""

    settings = _settings(project_root, environment)
    capital = inspect_database(settings.project_root, settings.paths.capital_database)
    market = inspect_market_database(settings.paths.market_database)
    payload = {
        "application": "hermes-capital",
        "version": DISPLAY_VERSION,
        "api_version": "v1",
        "environment": settings.environment.value,
        "configured_host": settings.application.core_host,
        "configured_port": settings.application.core_port,
        "loopback_only": True,
        "reload": False,
        "workers": 1,
        "docs_enabled": False,
        "capital": capital.as_dict(),
        "market": market.as_dict(),
        "security_schema_ready": capital.current_revision == capital.head_revision,
        "financial_reads_available": capital.initialized
        and capital.current_revision == capital.head_revision,
    }
    _emit(payload, as_json)


@api_app.command("routes")
def api_routes(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
) -> None:
    """List actual registered HTTP routes without starting a server."""

    settings = _settings(project_root, environment)
    app = create_app(settings)
    document = app.openapi()
    routes = [
        {"path": path, "methods": sorted(methods)}
        for path, methods in sorted(document["paths"].items())
    ]
    _emit({"api_version": "v1", "routes": routes}, True)
    app.state.container.close()


@api_app.command("openapi")
def api_openapi(
    output: Path = typer.Option(..., "--output", file_okay=True, dir_okay=False),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
) -> None:
    """Export the reproducible OpenAPI contract explicitly."""

    settings = _settings(project_root, environment)
    app = create_app(settings)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    app.state.container.close()
    typer.echo(str(output))


@api_app.command("serve")
def api_serve(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
    host: str | None = typer.Option(None, "--host"),
    port: int | None = typer.Option(None, "--port", min=1, max=65535),
) -> None:
    """Run one foreground loopback worker with reload disabled."""

    settings = _settings(project_root, environment)
    selected_host = settings.application.core_host if host is None else host
    if selected_host not in {"127.0.0.1", "localhost", "::1"}:
        raise typer.BadParameter(
            "The API may bind only to an explicit loopback host.", param_hint="--host"
        )
    selected_port = settings.application.core_port if port is None else port
    app = create_app(settings)
    uvicorn.run(
        app,
        host=selected_host,
        port=selected_port,
        workers=1,
        reload=False,
        access_log=False,
        proxy_headers=False,
    )


@principal_app.command("create")
def principal_create(
    name: str = typer.Option(..., "--name"),
    role: str = typer.Option("OBSERVER", "--role"),
    fund_id: list[str] = typer.Option([], "--fund-id"),
    account_id: list[str] = typer.Option([], "--account-id"),
    environment: str | None = typer.Option(None, "--environment"),
    principal_type: str = typer.Option("HUMAN", "--principal-type"),
    expires_at: str | None = typer.Option(None, "--expires-at"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
) -> None:
    """Create a principal and print its new token once."""

    settings = _settings(project_root, environment)
    selected_role = PrincipalRole(role.upper())
    selected_type = principal_type.upper()
    from hermes_capital.api.security.models import PrincipalType

    parsed_expiry = (
        None if expires_at is None else datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    )
    engine = _security_engine(settings)
    try:
        credential = SecurityService(engine, SystemClock()).provision(
            name=name,
            role=selected_role,
            principal_type=PrincipalType(selected_type),
            environment=settings.environment.value,
            fund_ids=fund_id,
            account_ids=account_id,
            expires_at=parsed_expiry,
            created_by="cli-explicit-provisioning",
        )
    finally:
        engine.dispose()
    _emit(
        {
            "principal": credential.principal.public_dict(),
            "credential_id": credential.credential_id,
            "token": credential.token,
            "warning": (
                "Store this token now; it is not persisted in plaintext and "
                "will not be shown again."
            ),
        }
    )


@principal_app.command("list")
def principal_list(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
) -> None:
    """List principals without displaying bearer tokens."""

    settings = _settings(project_root, environment)
    engine = _security_engine(settings)
    try:
        data = SecurityService(engine, SystemClock()).list_principals()
    finally:
        engine.dispose()
    _emit({"principals": data})


@principal_app.command("revoke")
def principal_revoke(
    principal_id: str = typer.Option(..., "--principal-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
) -> None:
    """Disable a principal and revoke all its credentials."""

    settings = _settings(project_root, environment)
    engine = _security_engine(settings)
    try:
        SecurityService(engine, SystemClock()).revoke(principal_id)
    finally:
        engine.dispose()
    _emit({"principal_id": principal_id, "revoked": True})


@principal_app.command("rotate")
def principal_rotate(
    principal_id: str = typer.Option(..., "--principal-id"),
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    environment: str | None = typer.Option(None, "--environment"),
) -> None:
    """Rotate a principal credential and print the new token once."""

    settings = _settings(project_root, environment)
    engine = _security_engine(settings)
    try:
        credential = SecurityService(engine, SystemClock()).rotate(principal_id)
    finally:
        engine.dispose()
    _emit(
        {
            "principal": credential.principal.public_dict(),
            "credential_id": credential.credential_id,
            "token": credential.token,
            "warning": (
                "Store this token now; it is not persisted in plaintext and "
                "will not be shown again."
            ),
        }
    )


@api_app.command("demo")
def api_demo(
    project_root: Path | None = typer.Option(
        None, "--project-root", file_okay=False, dir_okay=True
    ),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Run the isolated deterministic API demonstration."""

    from hermes_capital.api.demo import run_api_demo

    payload = run_api_demo(_root(project_root))
    _emit(payload, as_json)
