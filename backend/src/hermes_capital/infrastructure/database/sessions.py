"""Session lifecycle helpers."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from hermes_capital.core.exceptions import DatabaseError
from hermes_capital.infrastructure.database.engine import create_sqlite_engine


def create_session_factory(database_path: Path) -> tuple[Engine, sessionmaker[Session]]:
    """Create a SQLAlchemy session factory for one database path."""

    engine = create_sqlite_engine(database_path, create_parent=True)
    return engine, sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@contextmanager
def session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """Commit on success and roll back on any exception."""

    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception as exc:
        session.rollback()
        if isinstance(exc, DatabaseError):
            raise
        raise DatabaseError(
            "Database transaction rolled back", details={"error": str(exc)}
        ) from exc
    finally:
        session.close()
