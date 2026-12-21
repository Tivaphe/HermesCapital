"""Database CLI operations."""

from __future__ import annotations

from hermes_capital.core.settings import ProjectSettings
from hermes_capital.infrastructure.database.health import DatabaseStatus, inspect_database
from hermes_capital.infrastructure.database.migrations import upgrade_database


def database_status(settings: ProjectSettings) -> DatabaseStatus:
    """Inspect the configured database without creating it."""

    return inspect_database(settings.project_root, settings.paths.capital_database)


def database_upgrade(settings: ProjectSettings) -> None:
    """Apply pending Alembic migrations."""

    settings.paths.databases.mkdir(parents=True, exist_ok=True)
    upgrade_database(settings.project_root, settings.paths.capital_database)
