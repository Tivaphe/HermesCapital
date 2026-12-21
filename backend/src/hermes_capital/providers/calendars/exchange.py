"""Optional exchange_calendars-backed session qualification.

This library is a reproducible schedule source, not an official exchange
attestation.  The resulting calendar therefore reports its source explicitly
and is never sufficient for broker execution on its own.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.market_data import MarketSession, SessionState, TradingCalendar

_SUPPORTED = frozenset({"XPAR", "XAMS", "XETR", "XLON", "XNYS", "XNAS", "XTKS"})


class ExchangeCalendarsProvider:
    """Build schedules from the pinned exchange_calendars package."""

    def __init__(self) -> None:
        try:
            import exchange_calendars as xcals  # type: ignore[import-untyped]
        except ImportError as exc:  # pragma: no cover - exercised in minimal installs.
            raise RuntimeError("exchange_calendars is not installed") from exc
        self._xcals = xcals

    @property
    def version(self) -> str:
        return str(getattr(self._xcals, "__version__", "unknown"))

    def supports(self, venue_id: str) -> bool:
        return venue_id.upper() in _SUPPORTED

    def calendar(self, venue_id: str, *, start: datetime, end: datetime) -> TradingCalendar:
        normalized = venue_id.upper()
        if not self.supports(normalized):
            raise ValueError(f"Unsupported exchange_calendars venue: {normalized}")
        exchange = self._xcals.get_calendar(normalized)
        import pandas as pd  # type: ignore[import-untyped]

        start_session = pd.Timestamp(start.astimezone(UTC).date())
        end_session = pd.Timestamp(end.astimezone(UTC).date())
        schedule = exchange.schedule.loc[str(start_session.date()) : str(end_session.date())]
        sessions: list[MarketSession] = []
        for session_label, row in schedule.iterrows():
            opened = _timestamp(row["open"])
            closed = _timestamp(row["close"])
            breaks: list[tuple[datetime, datetime]] = []
            break_start = row.get("break_start")
            break_end = row.get("break_end")
            if (
                break_start is not None
                and break_end is not None
                and not pd.isna(break_start)
                and not pd.isna(break_end)
            ):
                breaks.append((_timestamp(break_start), _timestamp(break_end)))
            session_date = session_label.date().isoformat()
            sessions.append(
                MarketSession(
                    session_id=f"{normalized}-{session_date}",
                    venue_id=normalized,
                    open_at=opened,
                    close_at=closed,
                    timezone=str(exchange.tz),
                    state=SessionState.OPEN,
                    is_short=_is_short_session(exchange, session_label, opened, closed),
                    breaks=tuple(breaks),
                    source=f"exchange_calendars:{self.version}",
                )
            )
        return TradingCalendar(
            calendar_id=f"exchange_calendars:{normalized}",
            venue_id=normalized,
            timezone=str(exchange.tz),
            sessions=tuple(sessions),
            continuous=False,
            source=f"exchange_calendars:{self.version}",
        )


def _timestamp(value: Any) -> datetime:
    return ensure_aware_utc(value.to_pydatetime())


def _is_short_session(
    exchange: Any, session_label: Any, opened: datetime, closed: datetime
) -> bool:
    """Compare a session with the venue's regular local open/close span."""

    timezone = ZoneInfo(str(exchange.tz))
    regular_open = exchange.open_times[-1][1]
    regular_close = exchange.close_times[-1][1]
    expected_open = datetime.combine(session_label.date(), regular_open, timezone).astimezone(UTC)
    expected_close = datetime.combine(session_label.date(), regular_close, timezone).astimezone(UTC)
    expected_duration = (expected_close - expected_open).total_seconds()
    return (closed - opened).total_seconds() < expected_duration
