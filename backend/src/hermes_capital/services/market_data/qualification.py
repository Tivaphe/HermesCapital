"""Controlled M06 qualification boundary for M04 PAPER without rewriting broker code."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from hermes_capital.domain.market_data import (
    EligibilityScope,
    MarketDataIssue,
    MarketDataSelection,
    MarketIssueCode,
    ObservationType,
    SessionState,
)


@dataclass(frozen=True, slots=True)
class MarketDataQualification:
    """An explicit recommendation/qualification, not an execution command."""

    status: str
    scope: EligibilityScope
    observation_id: str | None
    reasons: tuple[MarketDataIssue, ...] = ()
    provider_id: str | None = None

    @property
    def eligible(self) -> bool:
        return self.status == "ELIGIBLE"

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "scope": self.scope.value,
            "observation_id": self.observation_id,
            "provider_id": self.provider_id,
            "eligible": self.eligible,
            "reasons": [reason.to_dict() for reason in self.reasons],
            "authority": "M04_REMAINS_EXECUTION_AUTHORITY",
        }


def qualify_for_m04(selection: MarketDataSelection) -> MarketDataQualification:
    """Return a controlled PAPER qualification without mutating M04/M03."""

    if not selection.eligible or selection.observation is None:
        initial_reasons = selection.issues or (
            MarketDataIssue(
                MarketIssueCode.OBSERVATION_MISSING, "Aucune observation admissible pour M04."
            ),
        )
        return MarketDataQualification(
            "REJECTED", EligibilityScope.EXECUTION, None, tuple(initial_reasons)
        )
    observation = selection.observation
    reasons: list[MarketDataIssue] = []
    if not observation.quality.execution_eligible:
        reasons.append(
            MarketDataIssue(
                MarketIssueCode.QUALITY_NOT_ELIGIBLE,
                "La qualité M06 n'autorise pas l'exécution.",
                reference=observation.observation_id,
            )
        )
    if observation.quality.session_state not in {SessionState.OPEN, SessionState.CONTINUOUS}:
        reasons.append(
            MarketDataIssue(
                MarketIssueCode.SESSION_CLOSED,
                "La session ne permet pas de qualifier cette observation pour M04.",
                reference=observation.session_id,
            )
        )
    if observation.observation_type not in {
        ObservationType.BID,
        ObservationType.ASK,
        ObservationType.BID_ASK,
        ObservationType.LAST_TRADE,
        ObservationType.MID,
    }:
        reasons.append(
            MarketDataIssue(
                MarketIssueCode.QUALITY_NOT_ELIGIBLE,
                "Une clôture ou une barre EOD n'est pas un flux d'exécution.",
                reference=observation.observation_id,
            )
        )
    status = "ELIGIBLE" if not reasons else "REJECTED"
    return MarketDataQualification(
        status,
        EligibilityScope.EXECUTION,
        observation.observation_id,
        tuple(reasons),
        observation.provider_id,
    )
