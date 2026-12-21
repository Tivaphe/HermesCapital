"""SQLAlchemy engine configuration for local SQLite."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event

from hermes_capital.core.exceptions import DatabaseError


def sqlite_url(database_path: Path) -> str:
    """Build a SQLAlchemy SQLite URL for an absolute path."""

    absolute = database_path.expanduser().resolve()
    return f"sqlite+pysqlite:///{absolute.as_posix()}"


def create_sqlite_engine(
    database_path: Path,
    *,
    create_parent: bool = False,
    echo: bool = False,
) -> Engine:
    """Create a configured SQLite engine without opening a connection yet."""

    path = database_path.expanduser().resolve()
    if create_parent:
        path.parent.mkdir(parents=True, exist_ok=True)
    elif not path.parent.is_dir():
        raise DatabaseError(f"Database parent directory does not exist: {path.parent}")

    engine = create_engine(
        sqlite_url(path),
        echo=echo,
        connect_args={"check_same_thread": False, "timeout": 30},
        pool_pre_ping=True,
    )

    @event.listens_for(engine, "connect")
    def _configure_connection(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.execute("PRAGMA busy_timeout = 30000")
            cursor.execute("PRAGMA journal_mode = WAL")
        finally:
            cursor.close()

    return engine
