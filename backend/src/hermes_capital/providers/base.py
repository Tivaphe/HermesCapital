"""Interchangeable provider contracts and bounded public-provider errors."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.market_data import (
    MarketDataErrorCode,
    MarketDataIssue,
    MarketDataProvider,
    MarketDataRequest,
    MarketObservation,
    ProviderHealth,
    ProviderMode,
)


@dataclass(frozen=True, slots=True)
class ProviderResponse:
    """A provider response before normalization/persistence."""

    provider_id: str
    observations: tuple[MarketObservation, ...] = ()
    issues: tuple[MarketDataIssue, ...] = ()
    request_id: str | None = None
    received_at: datetime | None = None
    mode: ProviderMode = ProviderMode.OFFLINE
    raw_payload_hash: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "mode", ProviderMode(self.mode))
        if self.received_at is not None:
            object.__setattr__(self, "received_at", ensure_aware_utc(self.received_at))
        object.__setattr__(self, "observations", tuple(self.observations))
        object.__setattr__(self, "issues", tuple(self.issues))

    @property
    def ok(self) -> bool:
        return bool(self.observations) and not any(
            issue.severity in {"ERROR", "CRITICAL"} for issue in self.issues
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "request_id": self.request_id,
            "observations": [item.to_dict() for item in self.observations],
            "issues": [item.to_dict() for item in self.issues],
            "received_at": None
            if self.received_at is None
            else self.received_at.isoformat().replace("+00:00", "Z"),
            "mode": self.mode.value,
            "raw_payload_hash": self.raw_payload_hash,
        }


class MarketDataProviderProtocol(Protocol):
    """Minimal provider boundary used by the service and tests."""

    @property
    def provider(self) -> MarketDataProvider: ...

    def fetch(self, request: MarketDataRequest) -> ProviderResponse: ...

    def health(self, now: datetime | None = None) -> ProviderHealth: ...


class ProviderError(RuntimeError):
    """Expected provider failure with a structured M06 error code."""

    def __init__(
        self, code: MarketDataErrorCode, message: str, *, details: dict[str, str] | None = None
    ) -> None:
        super().__init__(message)
        self.code = code
        self.details = details or {}


def issue_from_provider_error(
    error: ProviderError, reference: str | None = None
) -> MarketDataIssue:
    """Convert provider failures into a safe, serializable issue."""

    return MarketDataIssue(
        code=error.code,
        message=str(error),
        severity="ERROR",
        reference=reference,
        details=tuple(sorted(error.details.items())),
    )
