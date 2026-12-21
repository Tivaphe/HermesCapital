"""Experimental protocol identity, separate from funds and sessions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.identifiers import ExperimentId
from hermes_capital.domain.common.time import ensure_aware_utc


class ExperimentStatus(StrEnum):
    DRAFT = "DRAFT"
    SCHEDULED = "SCHEDULED"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    ARCHIVED = "ARCHIVED"


_ALLOWED_TRANSITIONS: dict[ExperimentStatus, frozenset[ExperimentStatus]] = {
    ExperimentStatus.DRAFT: frozenset({ExperimentStatus.SCHEDULED, ExperimentStatus.ARCHIVED}),
    ExperimentStatus.SCHEDULED: frozenset(
        {ExperimentStatus.ACTIVE, ExperimentStatus.PAUSED, ExperimentStatus.ARCHIVED}
    ),
    ExperimentStatus.ACTIVE: frozenset({ExperimentStatus.PAUSED, ExperimentStatus.COMPLETED}),
    ExperimentStatus.PAUSED: frozenset(
        {ExperimentStatus.ACTIVE, ExperimentStatus.COMPLETED, ExperimentStatus.ARCHIVED}
    ),
    ExperimentStatus.COMPLETED: frozenset({ExperimentStatus.ARCHIVED}),
    ExperimentStatus.ARCHIVED: frozenset(),
}


@dataclass(frozen=True, slots=True)
class Experiment:
    """Versioned protocol container for one or more future funds."""

    experiment_id: ExperimentId
    name: str
    protocol_version: str
    engine_version: str
    status: ExperimentStatus = ExperimentStatus.DRAFT
    description: str | None = None
    created_at: datetime | None = None
    planned_start_at: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    configuration_reference: str | None = None
    model_identity: str | None = None

    def __post_init__(self) -> None:
        for field_name, value in (
            ("name", self.name),
            ("protocol_version", self.protocol_version),
            ("engine_version", self.engine_version),
        ):
            if not value.strip():
                raise InvariantViolation(f"Experiment {field_name} is required")
        timestamps = [
            None if value is None else ensure_aware_utc(value)
            for value in (self.created_at, self.planned_start_at, self.started_at, self.ended_at)
        ]
        created, planned, started, ended = timestamps
        if started is not None and created is not None and started < created:
            raise InvariantViolation("Experiment start cannot precede creation")
        if ended is not None and started is not None and ended < started:
            raise InvariantViolation("Experiment end cannot precede start")
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "created_at", created)
        object.__setattr__(self, "planned_start_at", planned)
        object.__setattr__(self, "started_at", started)
        object.__setattr__(self, "ended_at", ended)

    def transition_to(self, status: ExperimentStatus) -> Experiment:
        if status is self.status:
            return self
        if status not in _ALLOWED_TRANSITIONS[self.status]:
            raise InvariantViolation(f"Experiment cannot transition from {self.status} to {status}")
        return Experiment(
            experiment_id=self.experiment_id,
            name=self.name,
            protocol_version=self.protocol_version,
            engine_version=self.engine_version,
            status=status,
            description=self.description,
            created_at=self.created_at,
            planned_start_at=self.planned_start_at,
            started_at=self.started_at,
            ended_at=self.ended_at,
            configuration_reference=self.configuration_reference,
            model_identity=self.model_identity,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "experiment_id": str(self.experiment_id),
            "name": self.name,
            "description": self.description,
            "protocol_version": self.protocol_version,
            "engine_version": self.engine_version,
            "status": self.status.value,
            "created_at": None if self.created_at is None else self.created_at.isoformat(),
            "planned_start_at": None
            if self.planned_start_at is None
            else self.planned_start_at.isoformat(),
            "started_at": None if self.started_at is None else self.started_at.isoformat(),
            "ended_at": None if self.ended_at is None else self.ended_at.isoformat(),
            "configuration_reference": self.configuration_reference,
            "model_identity": self.model_identity,
        }
