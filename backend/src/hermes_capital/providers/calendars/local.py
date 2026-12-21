"""Small, explicit calendar provider with no network dependency.

This is a deterministic fallback, not a claim that an exchange was open or
not suspended. Holidays are injected; unverified venues remain qualified.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from hermes_capital.domain.market_data import MarketSession, SessionState, TradingCalendar

_DEFAULT_HOLIDAYS: dict[str, frozenset[date]] = {
    "XPAR": frozenset({date(2026, 1, 1), date(2026, 4, 6), date(2026, 5, 1), date(2026, 12, 25)}),
    "XNYS": frozenset({date(2026, 1, 1), date(2026, 7, 3), date(2026, 12, 25)}),
}


class LocalCalendarProvider:
    """Generate weekday sessions for a declared venue and timezone."""

    def __init__(self, *, holidays: dict[str, frozenset[date]] | None = None) -> None:
        self._holidays = dict(_DEFAULT_HOLIDAYS)
        if holidays:
            self._holidays.update(holidays)

    def calendar(
        self,
        venue_id: str,
        *,
        timezone: str,
        start: datetime,
        end: datetime,
        open_time: time = time(9, 0),
        close_time: time = time(17, 30),
        continuous: bool = False,
    ) -> TradingCalendar:
        zone = ZoneInfo(timezone)
        start_local = start.astimezone(zone).date()
        end_local = end.astimezone(zone).date()
        sessions = sessions_between(
            venue_id,
            timezone=timezone,
            start=start_local,
            end=end_local,
            open_time=open_time,
            close_time=close_time,
            holidays=self._holidays.get(venue_id.upper(), frozenset()),
            continuous=continuous,
        )
        return TradingCalendar(
            calendar_id=f"local:{venue_id.upper()}",
            venue_id=venue_id.upper(),
            timezone=timezone,
            sessions=sessions,
            continuous=continuous,
            source="local.deterministic.fallback",
        )

    def state_at(
        self, venue_id: str, moment: datetime, *, timezone: str, continuous: bool = False
    ) -> SessionState:
        calendar = self.calendar(
            venue_id,
            timezone=timezone,
            start=moment - timedelta(days=2),
            end=moment + timedelta(days=2),
            continuous=continuous,
        )
        return calendar.state_at(moment)


def sessions_between(
    venue_id: str,
    *,
    timezone: str,
    start: date,
    end: date,
    open_time: time = time(9, 0),
    close_time: time = time(17, 30),
    holidays: frozenset[date] = frozenset(),
    continuous: bool = False,
) -> tuple[MarketSession, ...]:
    zone = ZoneInfo(timezone)
    if end < start:
        return ()
    output: list[MarketSession] = []
    current = start
    while current <= end:
        if continuous:
            opened = datetime.combine(current, time(0, 0), zone).astimezone(UTC)
            closed = (opened + timedelta(days=1)).astimezone(UTC)
            output.append(
                MarketSession(
                    session_id=f"{venue_id.upper()}-{current.isoformat()}",
                    venue_id=venue_id.upper(),
                    open_at=opened,
                    close_at=closed,
                    timezone=timezone,
                    state=SessionState.CONTINUOUS,
                    source="local.deterministic.crypto",
                )
            )
        elif current.weekday() < 5 and current not in holidays:
            opened = datetime.combine(current, open_time, zone).astimezone(UTC)
            closed = datetime.combine(current, close_time, zone).astimezone(UTC)
            output.append(
                MarketSession(
                    session_id=f"{venue_id.upper()}-{current.isoformat()}",
                    venue_id=venue_id.upper(),
                    open_at=opened,
                    close_at=closed,
                    timezone=timezone,
                    state=SessionState.OPEN,
                    source="local.deterministic.fallback",
                )
            )
        current += timedelta(days=1)
    return tuple(output)


def calendar_for(
    venue_id: str,
    *,
    start: datetime,
    end: datetime,
    source: str = "auto",
) -> TradingCalendar:
    """Return a library-backed schedule when available, else a conservative fallback.

    ``source=library`` is strict and raises when the optional/pinned library is
    unavailable; ``source=local`` explicitly requests the deterministic fallback.
    ``auto`` prefers the library only for its supported venues.
    """

    normalized = venue_id.upper()
    if source not in {"auto", "library", "local"}:
        raise ValueError("calendar source must be auto, library or local")
    if source in {"auto", "library"}:
        try:
            from hermes_capital.providers.calendars.exchange import ExchangeCalendarsProvider

            provider = ExchangeCalendarsProvider()
            if provider.supports(normalized):
                return provider.calendar(normalized, start=start, end=end)
        except (ImportError, RuntimeError, ValueError):
            if source == "library":
                raise
    if normalized in {"CRYPTO", "CRYPTO-UTC", "XCRY"}:
        return LocalCalendarProvider().calendar(
            normalized,
            timezone="UTC",
            start=start,
            end=end,
            continuous=True,
        )
    if normalized in {"XPAR", "XAMS"}:
        return LocalCalendarProvider().calendar(
            normalized,
            timezone="Europe/Paris",
            start=start,
            end=end,
        )
    if normalized in {"XNYS", "XNAS"}:
        return LocalCalendarProvider().calendar(
            normalized,
            timezone="America/New_York",
            start=start,
            end=end,
        )
    return TradingCalendar(
        calendar_id=f"unknown:{normalized}",
        venue_id=normalized,
        timezone="UTC",
        source="unknown",
    )
