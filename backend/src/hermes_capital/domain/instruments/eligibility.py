"""Explicit, time-bounded product eligibility metadata."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.provenance import Provenance
from hermes_capital.domain.common.time import ensure_aware_utc


class EligibilityStatus(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    INELIGIBLE = "INELIGIBLE"
    UNKNOWN = "UNKNOWN"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"


@dataclass(frozen=True, slots=True)
class Eligibility:
    """Eligibility assertion for one jurisdiction/account context."""

    jurisdiction: str
    investor_type: str
    account_type: str
    status: EligibilityStatus
    source: Provenance | None = None
    ucits: bool | None = None
    reason: str | None = None
    verified_at: datetime | None = None
    valid_until: datetime | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("jurisdiction", self.jurisdiction),
            ("investor_type", self.investor_type),
            ("account_type", self.account_type),
        ):
            if not value.strip():
                raise InvariantViolation(f"Eligibility {name} is required")
        verified = None if self.verified_at is None else ensure_aware_utc(self.verified_at)
        valid_until = None if self.valid_until is None else ensure_aware_utc(self.valid_until)
        if verified is not None and valid_until is not None and valid_until < verified:
            raise InvariantViolation("Eligibility validity cannot precede verification")
        object.__setattr__(self, "jurisdiction", self.jurisdiction.strip().upper())
        object.__setattr__(self, "investor_type", self.investor_type.strip())
        object.__setattr__(self, "account_type", self.account_type.strip())
        object.__setattr__(self, "verified_at", verified)
        object.__setattr__(self, "valid_until", valid_until)

    def is_admissible_at(self, moment: datetime) -> bool:
        if self.status is not EligibilityStatus.ELIGIBLE:
            return False
        instant = ensure_aware_utc(moment)
        return self.valid_until is None or instant < self.valid_until

    def to_dict(self) -> dict[str, object]:
        return {
            "jurisdiction": self.jurisdiction,
            "investor_type": self.investor_type,
            "account_type": self.account_type,
            "status": self.status.value,
            "source": None if self.source is None else self.source.to_dict(),
            "ucits": self.ucits,
            "reason": self.reason,
            "verified_at": None if self.verified_at is None else self.verified_at.isoformat(),
            "valid_until": None if self.valid_until is None else self.valid_until.isoformat(),
        }
