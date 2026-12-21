"""SQLite repository for immutable M06 observations and evidence."""

# ruff: noqa: E501

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hermes_capital.core.exceptions import DatabaseError
from hermes_capital.domain.market_data import (
    InstrumentIdentity,
    InstrumentListingIdentity,
    MarketDataIssue,
    MarketDataProvider,
    MarketDataRequest,
    MarketObservation,
    MarketSession,
    ProviderInstrumentMapping,
)
from hermes_capital.infrastructure.market_database.migrations import upgrade_market_database


@dataclass(frozen=True, slots=True)
class IngestionRecord:
    observation_id: str
    revision: int
    status: str
    content_hash: str
    issue_count: int = 0

    def to_dict(self) -> dict[str, object]:
        return {
            "observation_id": self.observation_id,
            "revision": self.revision,
            "status": self.status,
            "content_hash": self.content_hash,
            "issue_count": self.issue_count,
        }


class MarketDataRepository:
    """Insert-only observation store with an explicit current-revision pointer."""

    def __init__(self, database_path: Path, *, initialize: bool = True) -> None:
        self.database_path = database_path.expanduser().resolve()
        if initialize:
            upgrade_market_database(self.database_path)

    def _connect(self) -> sqlite3.Connection:
        if not self.database_path.is_file():
            raise DatabaseError(f"Market database does not exist: {self.database_path}")
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def register_provider(
        self, provider: MarketDataProvider, *, now: datetime | None = None
    ) -> None:
        timestamp = _timestamp(now or datetime.now(UTC))
        self._upsert_payload(
            "market_providers",
            "provider_id",
            provider.provider_id,
            provider.to_dict(),
            timestamp,
            ("updated_at",),
        )

    def register_instrument(
        self, instrument: InstrumentIdentity, *, now: datetime | None = None
    ) -> None:
        timestamp = _timestamp(now or datetime.now(UTC))
        self._upsert_payload(
            "market_instruments",
            "instrument_id",
            instrument.instrument_id,
            instrument.to_dict(),
            timestamp,
            ("updated_at",),
        )

    def register_listing(
        self, listing: InstrumentListingIdentity, *, now: datetime | None = None
    ) -> None:
        timestamp = _timestamp(now or datetime.now(UTC))
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO market_listings(listing_id, instrument_id, payload_json, updated_at) VALUES(?, ?, ?, ?) "
                "ON CONFLICT(listing_id) DO UPDATE SET instrument_id=excluded.instrument_id, payload_json=excluded.payload_json, updated_at=excluded.updated_at",
                (listing.listing_id, listing.instrument_id, _json(listing.to_dict()), timestamp),
            )

    def register_mapping(
        self, mapping: ProviderInstrumentMapping, *, now: datetime | None = None
    ) -> None:
        timestamp = _timestamp(now or datetime.now(UTC))
        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO market_provider_mappings(mapping_id, version, provider_id, instrument_id, listing_id, status, payload_json, created_at) VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    mapping.mapping_id,
                    mapping.version,
                    mapping.provider_id,
                    mapping.instrument_id,
                    mapping.listing_id,
                    mapping.status.value,
                    _json(mapping.to_dict()),
                    timestamp,
                ),
            )

    def register_session(self, session: MarketSession) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO market_sessions(session_id, venue_id, open_at, close_at, payload_json) VALUES(?, ?, ?, ?, ?)",
                (
                    session.session_id,
                    session.venue_id,
                    _timestamp(session.open_at),
                    _timestamp(session.close_at),
                    _json(session.to_dict()),
                ),
            )

    def store_observation(
        self,
        observation: MarketObservation,
        *,
        issues: tuple[MarketDataIssue, ...] = (),
        reason: str = "INGEST",
        now: datetime | None = None,
    ) -> IngestionRecord:
        """Store exactly once or append a new revision without overwriting history."""

        timestamp = _timestamp(now or datetime.now(UTC))
        payload = observation.to_dict()
        content_hash = observation.content_hash
        with self._connect() as connection:
            current = connection.execute(
                "SELECT revision, content_hash FROM market_observation_current WHERE observation_id = ?",
                (observation.observation_id,),
            ).fetchone()
            if current is not None and str(current["content_hash"]) == content_hash:
                revision = int(current["revision"])
                return IngestionRecord(
                    observation.observation_id, revision, "IDEMPOTENT", content_hash, len(issues)
                )
            revision = 1 if current is None else int(current["revision"]) + 1
            persisted = replace(observation, revision=revision)
            payload = persisted.to_dict()
            connection.execute(
                "INSERT INTO market_observations(observation_id, revision, content_hash, provider_id, instrument_id, listing_id, observation_type, market_event_at, available_at, quality_validation, quality_freshness, payload_json, stored_at) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    persisted.observation_id,
                    revision,
                    content_hash,
                    persisted.provider_id,
                    persisted.instrument_id,
                    persisted.listing_id,
                    persisted.observation_type.value,
                    _timestamp(persisted.market_event_at),
                    None if persisted.available_at is None else _timestamp(persisted.available_at),
                    persisted.quality.validation.value,
                    persisted.quality.freshness.value,
                    _json(payload),
                    timestamp,
                ),
            )
            connection.execute(
                "INSERT OR REPLACE INTO market_observation_current(observation_id, revision, content_hash) VALUES(?, ?, ?)",
                (persisted.observation_id, revision, content_hash),
            )
            connection.execute(
                "INSERT INTO market_revisions(revision_id, observation_id, revision, content_hash, received_at, reason) VALUES(?, ?, ?, ?, ?, ?)",
                (
                    f"{persisted.observation_id}:r{revision}",
                    persisted.observation_id,
                    revision,
                    content_hash,
                    _timestamp(persisted.received_at),
                    reason,
                ),
            )
            for index, issue in enumerate((*persisted.quality.issues, *issues)):
                connection.execute(
                    "INSERT OR REPLACE INTO market_issues(issue_id, observation_id, revision, code, severity, payload_json, created_at) VALUES(?, ?, ?, ?, ?, ?, ?)",
                    (
                        f"{persisted.observation_id}:r{revision}:i{index}",
                        persisted.observation_id,
                        revision,
                        issue.code.value,
                        issue.severity,
                        _json(issue.to_dict()),
                        timestamp,
                    ),
                )
            return IngestionRecord(
                persisted.observation_id, revision, "INSERTED", content_hash, len(issues)
            )

    def store_many(
        self,
        observations: tuple[MarketObservation, ...],
        *,
        issues: tuple[MarketDataIssue, ...] = (),
        reason: str = "INGEST",
        now: datetime | None = None,
    ) -> tuple[IngestionRecord, ...]:
        return tuple(
            self.store_observation(item, issues=issues, reason=reason, now=now)
            for item in observations
        )

    def current_observation(self, observation_id: str) -> MarketObservation | None:
        rows = self._rows(
            "SELECT o.payload_json FROM market_observations o JOIN market_observation_current c ON c.observation_id=o.observation_id AND c.revision=o.revision WHERE o.observation_id = ?",
            (observation_id,),
        )
        return (
            None
            if not rows
            else MarketObservation.from_dict(json.loads(str(rows[0]["payload_json"])))
        )

    def observation_revisions(self, observation_id: str) -> tuple[MarketObservation, ...]:
        rows = self._rows(
            "SELECT payload_json FROM market_observations WHERE observation_id = ? ORDER BY revision",
            (observation_id,),
        )
        return tuple(
            MarketObservation.from_dict(json.loads(str(row["payload_json"]))) for row in rows
        )

    def observations(
        self,
        *,
        instrument_id: str | None = None,
        listing_id: str | None = None,
        observation_types: tuple[str, ...] = (),
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        current_only: bool = True,
    ) -> tuple[MarketObservation, ...]:
        clauses: list[str] = []
        params: list[Any] = []
        if current_only:
            clauses.append(
                "EXISTS (SELECT 1 FROM market_observation_current c WHERE c.observation_id=o.observation_id AND c.revision=o.revision)"
            )
        if instrument_id is not None:
            clauses.append("o.instrument_id = ?")
            params.append(instrument_id)
        if listing_id is not None:
            clauses.append("o.listing_id = ?")
            params.append(listing_id)
        if observation_types:
            placeholders = ",".join("?" for _ in observation_types)
            clauses.append(f"o.observation_type IN ({placeholders})")
            params.extend(observation_types)
        if start_at is not None:
            clauses.append("o.market_event_at >= ?")
            params.append(_timestamp(start_at))
        if end_at is not None:
            clauses.append("o.market_event_at <= ?")
            params.append(_timestamp(end_at))
        where = " AND ".join(clauses) or "1=1"
        rows = self._rows(
            f"SELECT o.payload_json FROM market_observations o WHERE {where} ORDER BY o.market_event_at, o.observation_id, o.revision",
            tuple(params),
        )
        return tuple(
            MarketObservation.from_dict(json.loads(str(row["payload_json"]))) for row in rows
        )

    def providers(self) -> tuple[dict[str, Any], ...]:
        """Return the persisted, sanitized provider catalog."""

        rows = self._rows(
            "SELECT provider_id, payload_json, updated_at FROM market_providers "
            "ORDER BY provider_id"
        )
        return tuple(
            {
                "provider_id": str(row["provider_id"]),
                "updated_at": str(row["updated_at"]),
                **json.loads(str(row["payload_json"])),
            }
            for row in rows
        )

    def provider_mappings(
        self, *, provider_id: str | None = None, instrument_id: str | None = None
    ) -> tuple[dict[str, Any], ...]:
        clauses: list[str] = []
        params: list[str] = []
        if provider_id is not None:
            clauses.append("provider_id = ?")
            params.append(provider_id)
        if instrument_id is not None:
            clauses.append("instrument_id = ?")
            params.append(instrument_id)
        where = " AND ".join(clauses) or "1=1"
        rows = self._rows(
            f"SELECT payload_json FROM market_provider_mappings WHERE {where} ORDER BY provider_id, instrument_id, version",
            tuple(params),
        )
        return tuple(json.loads(str(row["payload_json"])) for row in rows)

    def issues(self, *, observation_id: str | None = None) -> tuple[dict[str, Any], ...]:
        if observation_id is None:
            rows = self._rows(
                "SELECT payload_json FROM market_issues ORDER BY created_at, issue_id"
            )
        else:
            rows = self._rows(
                "SELECT payload_json FROM market_issues WHERE observation_id = ? ORDER BY revision, issue_id",
                (observation_id,),
            )
        return tuple(json.loads(str(row["payload_json"])) for row in rows)

    def revisions(self, *, observation_id: str | None = None) -> tuple[dict[str, Any], ...]:
        if observation_id is None:
            rows = self._rows(
                "SELECT revision_id, observation_id, revision, content_hash, received_at, reason FROM market_revisions ORDER BY received_at, revision_id"
            )
        else:
            rows = self._rows(
                "SELECT revision_id, observation_id, revision, content_hash, received_at, reason FROM market_revisions WHERE observation_id = ? ORDER BY revision",
                (observation_id,),
            )
        return tuple(dict(row) for row in rows)

    def summary(self) -> dict[str, Any]:
        with self._connect() as connection:
            result: dict[str, Any] = {}
            for table in (
                "market_providers",
                "market_instruments",
                "market_listings",
                "market_provider_mappings",
                "market_observations",
                "market_observation_current",
                "market_issues",
                "market_sessions",
                "market_acquisitions",
                "market_cache",
            ):
                result[table] = int(
                    connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                )
            result["latest_observation_at"] = connection.execute(
                "SELECT max(market_event_at) FROM market_observations"
            ).fetchone()[0]
            return result

    def record_acquisition(
        self,
        acquisition_id: str,
        request: MarketDataRequest,
        provider_id: str,
        status: str,
        mode: str,
        payload: dict[str, Any],
        *,
        started_at: datetime,
        ended_at: datetime | None = None,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO market_acquisitions(acquisition_id, request_id, provider_id, started_at, ended_at, status, mode, payload_json) VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    acquisition_id,
                    request.request_id,
                    provider_id,
                    _timestamp(started_at),
                    None if ended_at is None else _timestamp(ended_at),
                    status,
                    mode,
                    _json(payload),
                ),
            )

    def acquisitions(self) -> tuple[dict[str, Any], ...]:
        rows = self._rows(
            "SELECT acquisition_id, request_id, provider_id, started_at, ended_at, status, mode, payload_json FROM market_acquisitions ORDER BY started_at, acquisition_id"
        )
        output: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["payload"] = json.loads(str(item.pop("payload_json")))
            output.append(item)
        return tuple(output)

    def _upsert_payload(
        self,
        table: str,
        key_column: str,
        key: str,
        payload: dict[str, Any],
        timestamp: str,
        extra_columns: tuple[str, ...],
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                f"INSERT INTO {table}({key_column}, payload_json, {extra_columns[0]}) VALUES(?, ?, ?) ON CONFLICT({key_column}) DO UPDATE SET payload_json=excluded.payload_json, {extra_columns[0]}=excluded.{extra_columns[0]}",
                (key, _json(payload), timestamp),
            )

    def _rows(self, query: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return list(connection.execute(query, params).fetchall())


def _json(payload: object) -> str:
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    )


def _timestamp(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Market repository timestamps must be timezone-aware")
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
