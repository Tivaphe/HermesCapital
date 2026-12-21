"""ESG preferences and strict exclusions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from hermes_capital.domain.common.exceptions import InvariantViolation


class SustainabilityMode(StrEnum):
    NEUTRAL = "NEUTRAL"
    PREFERENCE = "PREFERENCE"
    STRICT = "STRICT"
    CUSTOM = "CUSTOM"


@dataclass(frozen=True, slots=True)
class SustainabilityPolicy:
    """Scores are preferences; exclusions are separate hard constraints."""

    policy_id: str
    version: int
    mode: SustainabilityMode
    environment: int = 0
    social: int = 0
    governance: int = 0
    sector_preferences: tuple[tuple[str, int], ...] = ()
    strict_exclusions: frozenset[str] = frozenset()
    unknown_data_requires_review: bool = True

    def __post_init__(self) -> None:
        if self.version < 1:
            raise InvariantViolation("Sustainability policy version must be positive")
        for name, value in (
            ("environment", self.environment),
            ("social", self.social),
            ("governance", self.governance),
        ):
            if not -100 <= value <= 100:
                raise InvariantViolation(f"{name} preference must be between -100 and 100")
        sectors: list[tuple[str, int]] = []
        for sector, value in self.sector_preferences:
            normalized = sector.strip().lower()
            if not normalized or not -100 <= value <= 100:
                raise InvariantViolation(
                    "Sector preferences require a name and a score from -100 to 100"
                )
            sectors.append((normalized, value))
        if len({sector for sector, _ in sectors}) != len(sectors):
            raise InvariantViolation("Sector preferences cannot contain duplicate sectors")
        exclusions = frozenset(
            item.strip().lower() for item in self.strict_exclusions if item.strip()
        )
        object.__setattr__(self, "sector_preferences", tuple(sectors))
        object.__setattr__(self, "strict_exclusions", exclusions)

    def is_excluded(self, classification: str) -> bool:
        return classification.strip().lower() in self.strict_exclusions

    def sector_score(self, sector: str) -> int | None:
        normalized = sector.strip().lower()
        return next((score for name, score in self.sector_preferences if name == normalized), None)

    def to_dict(self) -> dict[str, object]:
        return {
            "policy_id": self.policy_id,
            "version": self.version,
            "mode": self.mode.value,
            "environment": self.environment,
            "social": self.social,
            "governance": self.governance,
            "sector_preferences": {name: score for name, score in self.sector_preferences},
            "strict_exclusions": sorted(self.strict_exclusions),
            "unknown_data_requires_review": self.unknown_data_requires_review,
        }
