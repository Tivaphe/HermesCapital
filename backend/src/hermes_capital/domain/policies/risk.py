"""Versioned configurable risk policies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.identifiers import PolicyId
from hermes_capital.domain.common.percentages import Percentage
from hermes_capital.domain.common.time import ensure_aware_utc


class RiskProfile(StrEnum):
    PRUDENT = "PRUDENT"
    BALANCED = "BALANCED"
    DYNAMIC = "DYNAMIC"
    AUTONOMOUS = "AUTONOMOUS"
    CUSTOM = "CUSTOM"


@dataclass(frozen=True, slots=True)
class RiskPolicy:
    """Risk parameters; thresholds trigger future review, not orders."""

    policy_id: PolicyId
    version: int
    effective_from: datetime
    profile: RiskProfile
    max_gross_exposure: Percentage
    max_position: Percentage
    max_crypto: Percentage
    max_sector: Percentage
    minimum_cash: Percentage
    allow_fractional: bool
    allow_hedging: bool
    drawdown_review_thresholds: tuple[Percentage, ...]
    direct_leverage: bool = False
    margin: bool = False
    short_selling: bool = False
    futures: bool = False
    options: bool = False

    def __post_init__(self) -> None:
        if self.version < 1:
            raise InvariantViolation("Risk policy version must be positive")
        thresholds = tuple(self.drawdown_review_thresholds)
        if any(
            current.ratio <= previous.ratio
            for previous, current in zip(thresholds, thresholds[1:], strict=False)
        ):
            raise InvariantViolation("Drawdown review thresholds must be strictly increasing")
        if any(value.ratio > 1 for value in thresholds):
            raise InvariantViolation("Drawdown review thresholds cannot exceed 100 percent")
        for field_name in ("direct_leverage", "margin", "short_selling", "futures", "options"):
            if getattr(self, field_name):
                raise InvariantViolation(f"V1 risk policy cannot enable {field_name}")
        object.__setattr__(self, "effective_from", ensure_aware_utc(self.effective_from))
        object.__setattr__(self, "drawdown_review_thresholds", thresholds)

    @classmethod
    def profile_defaults(
        cls,
        policy_id: PolicyId,
        version: int,
        effective_from: datetime,
        profile: RiskProfile,
    ) -> RiskPolicy:
        values = {
            RiskProfile.PRUDENT: (10, 5, 30, 10),
            RiskProfile.BALANCED: (20, 20, 45, 0),
            RiskProfile.DYNAMIC: (35, 50, 70, 0),
            RiskProfile.AUTONOMOUS: (100, 100, 100, 0),
            RiskProfile.CUSTOM: (100, 100, 100, 0),
        }
        max_position, max_crypto, max_sector, minimum_cash = values[profile]
        thresholds = tuple(Percentage.from_percent(value) for value in (10, 20, 35, 50, 75, 90))
        return cls(
            policy_id=policy_id,
            version=version,
            effective_from=effective_from,
            profile=profile,
            max_gross_exposure=Percentage.from_percent(100),
            max_position=Percentage.from_percent(max_position),
            max_crypto=Percentage.from_percent(max_crypto),
            max_sector=Percentage.from_percent(max_sector),
            minimum_cash=Percentage.from_percent(minimum_cash),
            allow_fractional=True,
            allow_hedging=True,
            drawdown_review_thresholds=thresholds,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "policy_id": str(self.policy_id),
            "version": self.version,
            "effective_from": self.effective_from.isoformat().replace("+00:00", "Z"),
            "profile": self.profile.value,
            "max_gross_exposure": self.max_gross_exposure.to_dict(),
            "max_position": self.max_position.to_dict(),
            "max_crypto": self.max_crypto.to_dict(),
            "max_sector": self.max_sector.to_dict(),
            "minimum_cash": self.minimum_cash.to_dict(),
            "allow_fractional": self.allow_fractional,
            "allow_hedging": self.allow_hedging,
            "drawdown_review_thresholds": [
                item.to_dict() for item in self.drawdown_review_thresholds
            ],
            "direct_leverage": self.direct_leverage,
            "margin": self.margin,
            "short_selling": self.short_selling,
            "futures": self.futures,
            "options": self.options,
        }
