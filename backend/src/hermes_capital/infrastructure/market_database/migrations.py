"""Independent SQLite migrations for M06 market data.

This chain never imports or alters the Alembic capital schema. It is kept
small and explicit because market observations are evidence, not accounting.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from hermes_capital.core.exceptions import MigrationError

MARKET_HEAD = "market_0001_initial"


@dataclass(frozen=True, slots=True)
class MarketDatabaseStatus:
    path: Path
    exists: bool
    journal_mode: str | None
    foreign_keys: bool | None
    integrity: str | None
    current_revision: str | None
    head_revision: str = MARKET_HEAD
    table_count: int = 0
    error: str | None = None

    @property
    def initialized(self) -> bool:
        return self.exists and self.current_revision == self.head_revision and self.error is None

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
            "table_count": self.table_count,
            "error": self.error,
        }


_SCHEMA = """
CREATE TABLE IF NOT EXISTS market_schema_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_providers (
    provider_id TEXT PRIMARY KEY,
    payload_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_instruments (
    instrument_id TEXT PRIMARY KEY,
    payload_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_listings (
    listing_id TEXT PRIMARY KEY,
    instrument_id TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_provider_mappings (
    mapping_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    provider_id TEXT NOT NULL,
    instrument_id TEXT NOT NULL,
    listing_id TEXT,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(mapping_id, version)
);
CREATE TABLE IF NOT EXISTS market_observations (
    observation_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    instrument_id TEXT NOT NULL,
    listing_id TEXT,
    observation_type TEXT NOT NULL,
    market_event_at TEXT NOT NULL,
    available_at TEXT,
    quality_validation TEXT NOT NULL,
    quality_freshness TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    stored_at TEXT NOT NULL,
    PRIMARY KEY(observation_id, revision)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_market_observations_current_hash
ON market_observations(observation_id, content_hash);
CREATE INDEX IF NOT EXISTS ix_market_observations_lookup
ON market_observations(instrument_id, listing_id, observation_type, market_event_at);
CREATE TABLE IF NOT EXISTS market_observation_current (
    observation_id TEXT PRIMARY KEY,
    revision INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    FOREIGN KEY(observation_id, revision)
        REFERENCES market_observations(observation_id, revision)
        ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS market_revisions (
    revision_id TEXT PRIMARY KEY,
    observation_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    received_at TEXT NOT NULL,
    reason TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_issues (
    issue_id TEXT PRIMARY KEY,
    observation_id TEXT,
    revision INTEGER,
    code TEXT NOT NULL,
    severity TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_sessions (
    session_id TEXT PRIMARY KEY,
    venue_id TEXT NOT NULL,
    open_at TEXT NOT NULL,
    close_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_acquisitions (
    acquisition_id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    status TEXT NOT NULL,
    mode TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_cache (
    cache_key TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL,
    received_at TEXT NOT NULL,
    expires_at TEXT,
    payload_json TEXT NOT NULL,
    content_hash TEXT NOT NULL
);
"""


def upgrade_market_database(database_path: Path) -> None:
    """Create/apply the independent market schema idempotently."""

    path = database_path.expanduser().resolve()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(path) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(_SCHEMA)
            connection.execute(
                "INSERT INTO market_schema_metadata(key, value) VALUES('revision', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (MARKET_HEAD,),
            )
            connection.execute(
                "INSERT INTO market_schema_metadata(key, value) VALUES('schema_version', '1') "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value"
            )
            connection.commit()
    except Exception as exc:
        raise MigrationError(
            "Market database migration failed", details={"path": str(path), "error": str(exc)}
        ) from exc


def current_market_revision(database_path: Path) -> str | None:
    """Read the market revision without creating the database."""

    path = database_path.expanduser().resolve()
    if not path.is_file():
        return None
    try:
        with sqlite3.connect(path) as connection:
            row = connection.execute(
                "SELECT value FROM market_schema_metadata WHERE key = 'revision'"
            ).fetchone()
            return None if row is None else str(row[0])
    except sqlite3.Error as exc:
        raise MigrationError(
            "Unable to inspect market migration revision", details={"error": str(exc)}
        ) from exc


def inspect_market_database(database_path: Path) -> MarketDatabaseStatus:
    """Non-destructively inspect market database health."""

    path = database_path.expanduser().resolve()
    if not path.is_file():
        return MarketDatabaseStatus(path, False, None, None, None, None)
    try:
        with sqlite3.connect(path) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            journal = str(connection.execute("PRAGMA journal_mode").fetchone()[0]).lower()
            foreign_keys = bool(connection.execute("PRAGMA foreign_keys").fetchone()[0])
            integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
            tables = int(
                connection.execute(
                    "SELECT count(*) FROM sqlite_master WHERE type='table'"
                ).fetchone()[0]
            )
        return MarketDatabaseStatus(
            path,
            True,
            journal,
            foreign_keys,
            integrity,
            current_market_revision(path),
            table_count=tables,
        )
    except Exception as exc:
        return MarketDatabaseStatus(path, True, None, None, None, None, error=str(exc))


def market_table_counts(database_path: Path) -> dict[str, int]:
    """Return deterministic table counts for diagnostics and reconciliation."""

    if not database_path.is_file():
        return {}
    with sqlite3.connect(database_path) as connection:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'market_%' "
            "ORDER BY name"
        ).fetchall()
        return {
            str(row[0]): int(connection.execute(f'SELECT count(*) FROM "{row[0]}"').fetchone()[0])
            for row in rows
        }
