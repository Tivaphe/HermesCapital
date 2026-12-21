"""Common health report primitives."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class HealthStatus(StrEnum):
    READY = "READY"
    OK = "OK"
    INVALID = "INVALID"
    ERROR = "ERROR"
    NOT_INITIALIZED = "NOT_INITIALIZED"
    NOT_CHECKED = "NOT_CHECKED"
    DISABLED = "DISABLED"


@dataclass(frozen=True, slots=True)
class HealthCheck:
    """One observable diagnostic result."""

    name: str
    status: HealthStatus
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "details": self.details,
        }


@dataclass(frozen=True, slots=True)
class HealthReport:
    """Collection of checks with a computed application status."""

    checks: tuple[HealthCheck, ...]

    @property
    def status(self) -> HealthStatus:
        blocking = {HealthStatus.INVALID, HealthStatus.ERROR}
        if any(check.status in blocking for check in self.checks):
            return HealthStatus.ERROR
        if any(check.status is HealthStatus.NOT_INITIALIZED for check in self.checks):
            return HealthStatus.NOT_INITIALIZED
        return HealthStatus.READY

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "checks": [check.as_dict() for check in self.checks],
        }
