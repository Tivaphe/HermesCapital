"""Typed accounting event references and supported event vocabulary."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from hermes_capital.domain.accounting.exceptions import UnsupportedAccountingEventError
from hermes_capital.domain.common.identifiers import AccountingEventId, ExperimentId, FundId
from hermes_capital.domain.common.time import ensure_aware_utc


class AccountingEventType(StrEnum):
    """Events accepted by the M03 accounting application boundary."""

    INITIAL_CAPITAL = "INITIAL_CAPITAL"
    CASH_RESERVATION = "CASH_RESERVATION"
    POSITION_RESERVATION = "POSITION_RESERVATION"
    ACQUISITION = "ACQUISITION"
    DISPOSAL = "DISPOSAL"
    FX_CONVERSION = "FX_CONVERSION"
    REVERSAL = "REVERSAL"


@dataclass(frozen=True, slots=True)
class AccountingReference:
    """Stable source reference for an internally normalized event."""

    source_type: str
    source_reference: str

    def __post_init__(self) -> None:
        if not self.source_type.strip() or not self.source_reference.strip():
            raise UnsupportedAccountingEventError("Accounting source reference is required")


@dataclass(frozen=True, slots=True)
class ReversalReference:
    """Audit information attached to a compensating transaction."""

    original_transaction_id: str
    reason: str
    authorization_context: str

    def __post_init__(self) -> None:
        if not self.original_transaction_id.strip():
            raise UnsupportedAccountingEventError("Original transaction reference is required")
        if not self.reason.strip() or not self.authorization_context.strip():
            raise UnsupportedAccountingEventError("Reversal reason and authorization are required")


@dataclass(frozen=True, slots=True)
class AccountingEvent:
    """Immutable event metadata stored beside a journal transaction."""

    event_id: AccountingEventId
    experiment_id: ExperimentId
    fund_id: FundId
    event_type: AccountingEventType
    effective_at: datetime
    recorded_at: datetime
    reference: AccountingReference
    payload_hash: str
    description: str

    def __post_init__(self) -> None:
        if not self.payload_hash.strip():
            raise UnsupportedAccountingEventError("Accounting event payload hash is required")
        if not self.description.strip():
            raise UnsupportedAccountingEventError("Accounting event description is required")
        effective = ensure_aware_utc(self.effective_at)
        recorded = ensure_aware_utc(self.recorded_at)
        if recorded < effective:
            raise UnsupportedAccountingEventError(
                "Event recorded time cannot precede effective time"
            )
        object.__setattr__(self, "effective_at", effective)
        object.__setattr__(self, "recorded_at", recorded)
