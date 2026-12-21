"""Offline SQLite backup and restore helpers using SQLite's backup API."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from hermes_capital.core.exceptions import DatabaseError


@dataclass(frozen=True, slots=True)
class BackupReport:
    """Facts observed during one consistent SQLite backup."""

    source: Path
    target: Path
    integrity: str
    foreign_keys: bool
    page_count: int

    def to_dict(self) -> dict[str, object]:
        return {
            "source": str(self.source),
            "target": str(self.target),
            "integrity": self.integrity,
            "foreign_keys": self.foreign_keys,
            "page_count": self.page_count,
        }


def backup_database(source: Path, target: Path, *, overwrite: bool = False) -> BackupReport:
    """Create a consistent backup without copying an active WAL file manually."""

    source_path = source.expanduser().resolve()
    target_path = target.expanduser().resolve()
    if not source_path.is_file():
        raise DatabaseError(f"SQLite source database does not exist: {source_path}")
    if target_path.exists() and not overwrite:
        raise DatabaseError(f"Backup target already exists: {target_path}")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with (
            sqlite3.connect(source_path) as source_connection,
            sqlite3.connect(target_path) as target_connection,
        ):
            source_connection.backup(target_connection)
            integrity = str(target_connection.execute("PRAGMA integrity_check").fetchone()[0])
            foreign_keys = bool(target_connection.execute("PRAGMA foreign_keys").fetchone()[0])
            page_count = int(target_connection.execute("PRAGMA page_count").fetchone()[0])
    except sqlite3.Error as exc:
        raise DatabaseError("SQLite backup failed", details={"error": str(exc)}) from exc
    if integrity != "ok":
        raise DatabaseError(
            "SQLite backup integrity check failed", details={"integrity": integrity}
        )
    return BackupReport(source_path, target_path, integrity, foreign_keys, page_count)


def restore_database(source: Path, target: Path, *, overwrite: bool = False) -> BackupReport:
    """Restore a previously verified SQLite backup into a new local database."""

    return backup_database(source, target, overwrite=overwrite)
