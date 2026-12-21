"""Alembic migration helpers."""

from __future__ import annotations

import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory

from hermes_capital.core.exceptions import MigrationError
from hermes_capital.infrastructure.database.engine import create_sqlite_engine, sqlite_url


def _alembic_config(project_root: Path, database_path: Path) -> Config:
    """Build an Alembic configuration without relying on the current directory."""

    config_path = project_root / "alembic.ini"
    migrations_path = project_root / "backend" / "migrations"
    if not config_path.is_file() or not migrations_path.is_dir():
        raise MigrationError("Alembic configuration is missing from the project")

    config = Config(str(config_path))
    config.set_main_option("script_location", str(migrations_path))
    config.set_main_option("sqlalchemy.url", sqlite_url(database_path))
    source_path = str(project_root / "backend" / "src")
    if source_path not in sys.path:
        sys.path.insert(0, source_path)
    return config


def migration_head(project_root: Path) -> str | None:
    """Return the repository's latest migration revision."""

    try:
        config = Config(str(project_root / "alembic.ini"))
        config.set_main_option("script_location", str(project_root / "backend" / "migrations"))
        return ScriptDirectory.from_config(config).get_current_head()
    except Exception as exc:
        raise MigrationError(
            "Unable to read Alembic migration head", details={"error": str(exc)}
        ) from exc


def current_revision(project_root: Path, database_path: Path) -> str | None:
    """Return the revision recorded by an existing database."""

    if not database_path.is_file():
        return None
    engine = create_sqlite_engine(database_path)
    try:
        with engine.connect() as connection:
            return MigrationContext.configure(connection).get_current_revision()
    except Exception as exc:
        raise MigrationError(
            "Unable to inspect database migration revision", details={"error": str(exc)}
        ) from exc
    finally:
        engine.dispose()


def upgrade_database(project_root: Path, database_path: Path, revision: str = "head") -> None:
    """Apply migrations without deleting or replacing an existing database."""

    try:
        database_path.parent.mkdir(parents=True, exist_ok=True)
        config = _alembic_config(project_root, database_path)
        command.upgrade(config, revision)
    except Exception as exc:
        if isinstance(exc, MigrationError):
            raise
        raise MigrationError("Database migration failed", details={"error": str(exc)}) from exc
