"""Local deterministic response cache for M06."""

# ruff: noqa: E501

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class CacheEntry:
    cache_key: str
    provider_id: str
    received_at: datetime
    expires_at: datetime | None
    payload: dict[str, Any]
    content_hash: str

    @property
    def stale(self) -> bool:
        return self.expires_at is not None and self.expires_at <= datetime.now(UTC)

    def to_dict(self) -> dict[str, Any]:
        return {
            "cache_key": self.cache_key,
            "provider_id": self.provider_id,
            "received_at": self.received_at.isoformat().replace("+00:00", "Z"),
            "expires_at": None
            if self.expires_at is None
            else self.expires_at.isoformat().replace("+00:00", "Z"),
            "payload": self.payload,
            "content_hash": self.content_hash,
            "stale": self.stale,
        }


class MarketCache:
    """Cache only responses; it is never used as a substitute for provenance."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path.expanduser().resolve()

    def put(
        self,
        cache_key: str,
        provider_id: str,
        payload: dict[str, Any],
        *,
        received_at: datetime,
        expires_at: datetime | None = None,
    ) -> CacheEntry:
        received = _aware(received_at)
        expires = None if expires_at is None else _aware(expires_at)
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        content_hash = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        with sqlite3.connect(self.database_path) as connection:
            connection.execute(
                "INSERT OR REPLACE INTO market_cache(cache_key, provider_id, received_at, expires_at, payload_json, content_hash) VALUES(?, ?, ?, ?, ?, ?)",
                (
                    cache_key,
                    provider_id,
                    _timestamp(received),
                    None if expires is None else _timestamp(expires),
                    encoded,
                    content_hash,
                ),
            )
        return CacheEntry(cache_key, provider_id, received, expires, payload, content_hash)

    def get(self, cache_key: str) -> CacheEntry | None:
        with sqlite3.connect(self.database_path) as connection:
            row = connection.execute(
                "SELECT cache_key, provider_id, received_at, expires_at, payload_json, content_hash FROM market_cache WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
        if row is None:
            return None
        return CacheEntry(
            cache_key=str(row[0]),
            provider_id=str(row[1]),
            received_at=_parse(str(row[2])),
            expires_at=None if row[3] is None else _parse(str(row[3])),
            payload=json.loads(str(row[4])),
            content_hash=str(row[5]),
        )

    def delete(self, cache_key: str) -> None:
        with sqlite3.connect(self.database_path) as connection:
            connection.execute("DELETE FROM market_cache WHERE cache_key = ?", (cache_key,))

    def clear(self) -> int:
        with sqlite3.connect(self.database_path) as connection:
            cursor = connection.execute("DELETE FROM market_cache")
            return int(cursor.rowcount)


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Cache timestamps must be timezone-aware")
    return value.astimezone(UTC)


def _timestamp(value: datetime) -> str:
    return _aware(value).isoformat().replace("+00:00", "Z")


def _parse(value: str) -> datetime:
    return _aware(datetime.fromisoformat(value.replace("Z", "+00:00")))
