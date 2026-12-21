"""Trading venue identity and market-time metadata."""

from __future__ import annotations

from dataclasses import dataclass

from hermes_capital.domain.common.exceptions import InvariantViolation, TemporalDataError
from hermes_capital.domain.common.identifiers import VenueId
from hermes_capital.domain.common.time import timezone_or_error


@dataclass(frozen=True, slots=True)
class TradingVenue:
    """A market venue, not a data provider or a broker account."""

    venue_id: VenueId
    name: str
    mic: str | None
    timezone: str
    country_code: str | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise InvariantViolation("Trading venue name is required")
        if self.mic is not None:
            mic = self.mic.strip().upper()
            if len(mic) != 4 or not mic.isascii() or not mic.isalnum():
                raise InvariantViolation("MIC must contain four ASCII alphanumeric characters")
            object.__setattr__(self, "mic", mic)
        try:
            timezone_or_error(self.timezone)
        except TemporalDataError as exc:
            raise InvariantViolation("Venue timezone must be an IANA timezone") from exc
        if self.country_code is not None:
            country = self.country_code.strip().upper()
            if len(country) != 2 or not country.isascii() or not country.isalpha():
                raise InvariantViolation("Venue country code must contain two ASCII letters")
            object.__setattr__(self, "country_code", country)
        object.__setattr__(self, "name", self.name.strip())

    def to_dict(self) -> dict[str, object]:
        return {
            "venue_id": str(self.venue_id),
            "name": self.name,
            "mic": self.mic,
            "timezone": self.timezone,
            "country_code": self.country_code,
        }
