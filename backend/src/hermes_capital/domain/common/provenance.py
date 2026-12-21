"""Provenance and temporal admissibility metadata."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from hermes_capital.domain.common.exceptions import TemporalDataError
from hermes_capital.domain.common.time import ensure_aware_utc


class DataQuality(StrEnum):
    """Quality state attached to externally sourced observations."""

    FRESH = "FRESH"
    DELAYED = "DELAYED"
    STALE = "STALE"
    ESTIMATED = "ESTIMATED"
    INVALID = "INVALID"
    MISSING = "MISSING"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True, slots=True)
class ValidityWindow:
    """Optional validity interval for a piece of metadata."""

    valid_from: datetime | None = None
    valid_until: datetime | None = None

    def __post_init__(self) -> None:
        start = None if self.valid_from is None else ensure_aware_utc(self.valid_from)
        end = None if self.valid_until is None else ensure_aware_utc(self.valid_until)
        if start is not None and end is not None and end < start:
            raise TemporalDataError("valid_until cannot precede valid_from")
        object.__setattr__(self, "valid_from", start)
        object.__setattr__(self, "valid_until", end)

    def contains(self, moment: datetime) -> bool:
        instant = ensure_aware_utc(moment)
        if self.valid_from is not None and instant < self.valid_from:
            return False
        return not (self.valid_until is not None and instant >= self.valid_until)


@dataclass(frozen=True, slots=True)
class Provenance:
    """Source metadata for a fact or observation.

    ``available_at`` is intentionally optional: an unknown publication
    timestamp must not be invented by the domain.
    """

    source: str
    observed_at: datetime
    available_at: datetime | None = None
    reference: str | None = None
    quality: DataQuality = DataQuality.UNKNOWN
    validity: ValidityWindow = ValidityWindow()

    def __post_init__(self) -> None:
        if not self.source.strip():
            raise TemporalDataError("A provenance source is required")
        observed = ensure_aware_utc(self.observed_at)
        available = None if self.available_at is None else ensure_aware_utc(self.available_at)
        object.__setattr__(self, "observed_at", observed)
        object.__setattr__(self, "available_at", available)

    def was_available_at(self, moment: datetime) -> bool | None:
        """Return false, true or unknown without assuming an unknown timestamp."""

        instant = ensure_aware_utc(moment)
        if self.available_at is None:
            return None
        return self.available_at <= instant

    def is_admissible_at(self, moment: datetime) -> bool | None:
        """Check both source availability and metadata validity."""

        available = self.was_available_at(moment)
        if available is False:
            return False
        if not self.validity.contains(moment):
            return False
        return available

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "observed_at": self.observed_at.isoformat().replace("+00:00", "Z"),
            "available_at": (
                None
                if self.available_at is None
                else self.available_at.isoformat().replace("+00:00", "Z")
            ),
            "reference": self.reference,
            "quality": self.quality.value,
            "valid_from": (
                None
                if self.validity.valid_from is None
                else self.validity.valid_from.isoformat().replace("+00:00", "Z")
            ),
            "valid_until": (
                None
                if self.validity.valid_until is None
                else self.validity.valid_until.isoformat().replace("+00:00", "Z")
            ),
        }
