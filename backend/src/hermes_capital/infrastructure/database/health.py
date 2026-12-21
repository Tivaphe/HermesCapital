"""Non-destructive SQLite health inspection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import text

from hermes_capital.core.exceptions import DatabaseError
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.migrations import current_revision, migration_head


@dataclass(frozen=True, slots=True)
class DatabaseStatus:
    """Observable status of the technical application database."""

    path: Path
    exists: bool
    journal_mode: str | None
    foreign_keys: bool | None
    integrity: str | None
    current_revision: str | None
    head_revision: str | None
    error: str | None = None

    @property
    def initialized(self) -> bool:
        return self.exists and self.current_revision is not None

    def as_dict(self) -> dict[str, object]:
        return {
            "path": str(self.path),
            "exists": self.exists,
            "journal_mode": self.journal_mode,
            "foreign_keys": self.foreign_keys,
            "integrity": self.integrity,
            "current_revision": self.current_revision,
            "head_revision": self.head_revision,
            "initialized": self.initialized,
            "error": self.error,
        }


def inspect_database(project_root: Path, database_path: Path) -> DatabaseStatus:
    """Inspect an existing database without creating or migrating it."""

    path = database_path.expanduser().resolve()
    head = migration_head(project_root)
    if not path.is_file():
        return DatabaseStatus(path, False, None, None, None, None, head)

    engine = create_sqlite_engine(path)
    try:
        with engine.connect() as connection:
            journal_mode = str(connection.execute(text("PRAGMA journal_mode")).scalar_one()).lower()
            foreign_keys = bool(connection.execute(text("PRAGMA foreign_keys")).scalar_one())
            integrity = str(connection.execute(text("PRAGMA integrity_check")).scalar_one())
        current = current_revision(project_root, path)
        return DatabaseStatus(path, True, journal_mode, foreign_keys, integrity, current, head)
    except Exception as exc:
        if isinstance(exc, DatabaseError):
            raise
        return DatabaseStatus(path, True, None, None, None, None, head, error=str(exc))
    finally:
        engine.dispose()
