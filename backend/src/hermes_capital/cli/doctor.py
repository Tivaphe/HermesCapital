"""Non-destructive application diagnostic."""

from __future__ import annotations

import platform
import socket
import sys
from pathlib import Path
from typing import Any

from hermes_capital.core.health import HealthCheck, HealthReport, HealthStatus
from hermes_capital.core.settings import load_project_settings


def _port_status(host: str, port: int) -> HealthCheck:
    """Check whether a configured local port can be bound, without listening."""

    sock = socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
    except OSError as exc:
        return HealthCheck(
            f"port:{port}",
            HealthStatus.ERROR,
            "Port is not available",
            {"host": host, "port": port, "error": str(exc)},
        )
    finally:
        sock.close()
    return HealthCheck(
        f"port:{port}",
        HealthStatus.OK,
        "Port is available",
        {"host": host, "port": port},
    )


def collect_doctor_report(project_root: Path, environment: str | None = None) -> HealthReport:
    """Collect real, non-destructive checks for the selected environment."""

    checks: list[HealthCheck] = [
        HealthCheck(
            "system",
            HealthStatus.OK,
            "Runtime information collected",
            {"operating_system": platform.platform(), "python": sys.version.split()[0]},
        )
    ]

    try:
        settings = load_project_settings(project_root, environment=environment)
    except Exception as exc:
        checks.append(HealthCheck("configuration", HealthStatus.INVALID, str(exc)))
        return HealthReport(tuple(checks))

    checks.append(
        HealthCheck(
            "configuration",
            HealthStatus.OK,
            "Application and fund configuration are valid",
            {"environment": settings.environment.value, "fund_mode": settings.fund.fund.mode},
        )
    )

    readiness = settings.paths.readiness()
    missing = [path for path, ready in readiness.items() if not ready]
    checks.append(
        HealthCheck(
            "runtime_directories",
            HealthStatus.OK if not missing else HealthStatus.NOT_INITIALIZED,
            "Runtime directories are ready"
            if not missing
            else "Runtime directories are not initialized",
            {"missing": missing, "environment_root": str(settings.paths.environment_root)},
        )
    )

    try:
        from hermes_capital.infrastructure.database.health import inspect_database

        database = inspect_database(settings.project_root, settings.paths.capital_database)
        if not database.exists:
            checks.append(
                HealthCheck(
                    "database",
                    HealthStatus.NOT_INITIALIZED,
                    "SQLite database is not initialized",
                    database.as_dict(),
                )
            )
        elif database.error:
            checks.append(
                HealthCheck("database", HealthStatus.ERROR, database.error, database.as_dict())
            )
        else:
            database_status = HealthStatus.OK
            if (
                database.integrity != "ok"
                or not database.foreign_keys
                or database.journal_mode != "wal"
            ):
                database_status = HealthStatus.ERROR
            checks.append(
                HealthCheck(
                    "database",
                    database_status,
                    "SQLite database inspected",
                    database.as_dict(),
                )
            )
    except Exception as exc:
        checks.append(
            HealthCheck("database", HealthStatus.NOT_CHECKED, f"Database tools unavailable: {exc}")
        )

    checks.extend(
        [
            _port_status(settings.application.core_host, settings.application.core_port),
            _port_status(settings.application.observer_host, settings.application.observer_port),
            HealthCheck(
                "network_providers",
                HealthStatus.OK
                if settings.application.enable_network_providers
                else HealthStatus.DISABLED,
                "Enabled" if settings.application.enable_network_providers else "Disabled",
            ),
            HealthCheck(
                "autonomous_agent",
                HealthStatus.OK if settings.application.enable_agent else HealthStatus.DISABLED,
                "Enabled" if settings.application.enable_agent else "Disabled",
            ),
            HealthCheck(
                "strata", HealthStatus.NOT_CHECKED, "External service checks are disabled in M01"
            ),
            HealthCheck(
                "hermes", HealthStatus.NOT_CHECKED, "External service checks are disabled in M01"
            ),
        ]
    )

    return HealthReport(tuple(checks))


def report_to_json(report: HealthReport) -> dict[str, Any]:
    """Return a JSON-compatible diagnostic payload."""

    return report.as_dict()
