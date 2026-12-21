"""Paper fund identity and lifecycle, without valuation or ledger logic."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.identifiers import ExperimentId, FundId, MandateId
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.money import Money


class FundMode(StrEnum):
    PAPER = "PAPER"


class FundStatus(StrEnum):
    DRAFT = "DRAFT"
    READY = "READY"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    CAPITAL_EXHAUSTED = "CAPITAL_EXHAUSTED"
    TERMINATED = "TERMINATED"
    ARCHIVED = "ARCHIVED"


_ALLOWED_TRANSITIONS: dict[FundStatus, frozenset[FundStatus]] = {
    FundStatus.DRAFT: frozenset({FundStatus.READY, FundStatus.ARCHIVED}),
    FundStatus.READY: frozenset({FundStatus.ACTIVE, FundStatus.PAUSED, FundStatus.ARCHIVED}),
    FundStatus.ACTIVE: frozenset(
        {FundStatus.PAUSED, FundStatus.CAPITAL_EXHAUSTED, FundStatus.TERMINATED}
    ),
    FundStatus.PAUSED: frozenset({FundStatus.ACTIVE, FundStatus.TERMINATED, FundStatus.ARCHIVED}),
    FundStatus.CAPITAL_EXHAUSTED: frozenset(
        {FundStatus.PAUSED, FundStatus.TERMINATED, FundStatus.ARCHIVED}
    ),
    FundStatus.TERMINATED: frozenset({FundStatus.ARCHIVED}),
    FundStatus.ARCHIVED: frozenset(),
}

INITIAL_EXPERIMENT_MIN_CAPITAL = Decimal("5000.00")
INITIAL_EXPERIMENT_MAX_CAPITAL = Decimal("10000.00")


def validate_initial_experiment_capital(capital: Money) -> Money:
    """Validate the initial experiment range without constraining Money globally."""

    if capital.currency != "EUR":
        raise InvariantViolation("The initial Hermes Capital experiment uses EUR")
    if not INITIAL_EXPERIMENT_MIN_CAPITAL <= capital.amount <= INITIAL_EXPERIMENT_MAX_CAPITAL:
        raise InvariantViolation("Initial experiment capital must be between 5,000 and 10,000 EUR")
    return capital


@dataclass(frozen=True, slots=True)
class Fund:
    """A paper fund identity; capital evolution belongs to future services."""

    fund_id: FundId
    experiment_id: ExperimentId
    name: str
    base_currency: str
    initial_capital: Money
    mode: FundMode = FundMode.PAPER
    status: FundStatus = FundStatus.DRAFT
    created_at: datetime | None = None
    launched_at: datetime | None = None
    active_mandate_id: MandateId | None = None
    mandate_version: int | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise InvariantViolation("Fund name is required")
        currency = self.base_currency.strip().upper()
        if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
            raise InvariantViolation("Fund base_currency must be a three-letter code")
        if self.initial_capital.currency != currency:
            raise InvariantViolation("Initial capital currency must match the fund base currency")
        if self.initial_capital.amount <= 0:
            raise InvariantViolation("Initial capital must be strictly positive")
        if self.mode is not FundMode.PAPER:
            raise InvariantViolation("Only PAPER fund mode is supported")
        created = None if self.created_at is None else ensure_aware_utc(self.created_at)
        launched = None if self.launched_at is None else ensure_aware_utc(self.launched_at)
        if launched is not None and created is not None and launched < created:
            raise InvariantViolation("Fund launch cannot precede creation")
        if self.status is FundStatus.ACTIVE and launched is None:
            raise InvariantViolation("An active fund requires launched_at")
        if self.mandate_version is not None and self.mandate_version < 1:
            raise InvariantViolation("Mandate version must be positive")
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "base_currency", currency)
        object.__setattr__(self, "created_at", created)
        object.__setattr__(self, "launched_at", launched)

    def transition_to(
        self,
        status: FundStatus,
        *,
        launched_at: datetime | None = None,
    ) -> Fund:
        if status is self.status:
            return self
        if status not in _ALLOWED_TRANSITIONS[self.status]:
            raise InvariantViolation(f"Fund cannot transition from {self.status} to {status}")
        launch = self.launched_at
        if status is FundStatus.ACTIVE:
            launch = ensure_aware_utc(launched_at) if launched_at is not None else launch
            if launch is None:
                raise InvariantViolation("Activating a fund requires launched_at")
        return Fund(
            fund_id=self.fund_id,
            experiment_id=self.experiment_id,
            name=self.name,
            base_currency=self.base_currency,
            initial_capital=self.initial_capital,
            mode=self.mode,
            status=status,
            created_at=self.created_at,
            launched_at=launch,
            active_mandate_id=self.active_mandate_id,
            mandate_version=self.mandate_version,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "fund_id": str(self.fund_id),
            "experiment_id": str(self.experiment_id),
            "name": self.name,
            "base_currency": self.base_currency,
            "initial_capital": self.initial_capital.to_dict(),
            "mode": self.mode.value,
            "status": self.status.value,
            "created_at": None if self.created_at is None else self.created_at.isoformat(),
            "launched_at": None if self.launched_at is None else self.launched_at.isoformat(),
            "active_mandate_id": None
            if self.active_mandate_id is None
            else str(self.active_mandate_id),
            "mandate_version": self.mandate_version,
        }
