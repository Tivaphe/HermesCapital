from datetime import UTC, datetime, timedelta
from pathlib import Path

from hermes_capital.infrastructure.market_cache import MarketCache
from hermes_capital.infrastructure.market_database import upgrade_market_database


def test_cache_is_local_hashable_and_explicitly_stale(tmp_path: Path) -> None:
    database = tmp_path / "market.sqlite3"
    upgrade_market_database(database)
    cache = MarketCache(database)
    now = datetime(2026, 1, 2, 16, tzinfo=UTC)
    entry = cache.put(
        "quote:listing",
        "synthetic.m06",
        {"value": "10.00", "currency": "EUR"},
        received_at=now,
        expires_at=now - timedelta(seconds=1),
    )
    restored = cache.get("quote:listing")
    assert restored is not None
    assert restored.content_hash == entry.content_hash
    assert restored.stale
    assert cache.clear() == 1
    assert cache.get("quote:listing") is None
