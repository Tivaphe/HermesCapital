"""Stable, typed business identifiers for the pure domain."""

from __future__ import annotations

from typing import NewType
from uuid import UUID, uuid4

from hermes_capital.domain.common.exceptions import InvalidIdentifierError

FundId = NewType("FundId", str)
ExperimentId = NewType("ExperimentId", str)
AccountId = NewType("AccountId", str)
InstrumentId = NewType("InstrumentId", str)
ListingId = NewType("ListingId", str)
VenueId = NewType("VenueId", str)
PositionId = NewType("PositionId", str)
MandateId = NewType("MandateId", str)
PolicyId = NewType("PolicyId", str)
LedgerAccountId = NewType("LedgerAccountId", str)
AccountingEventId = NewType("AccountingEventId", str)
JournalTransactionId = NewType("JournalTransactionId", str)
JournalLineId = NewType("JournalLineId", str)
LedgerRevisionId = NewType("LedgerRevisionId", str)
ReservationId = NewType("ReservationId", str)
ReservationEventId = NewType("ReservationEventId", str)
QuantityMovementId = NewType("QuantityMovementId", str)
CostBasisMovementId = NewType("CostBasisMovementId", str)
IdempotencyRecordId = NewType("IdempotencyRecordId", str)
AccountingPolicyId = NewType("AccountingPolicyId", str)

_PREFIXES = {
    "FUND",
    "EXPERIMENT",
    "ACCOUNT",
    "INSTRUMENT",
    "LISTING",
    "VENUE",
    "POSITION",
    "MANDATE",
    "POLICY",
    "LEDGER_ACCOUNT",
    "ACCOUNTING_EVENT",
    "JOURNAL_TRANSACTION",
    "JOURNAL_LINE",
    "LEDGER_REVISION",
    "RESERVATION",
    "RESERVATION_EVENT",
    "QUANTITY_MOVEMENT",
    "COST_BASIS_MOVEMENT",
    "IDEMPOTENCY",
    "ACCOUNTING_POLICY",
}


def new_business_id(prefix: str) -> str:
    """Create a UUID-backed identifier with a stable human-facing prefix."""

    normalized = prefix.strip().upper().replace(" ", "-")
    if normalized not in _PREFIXES:
        raise InvalidIdentifierError(f"Unsupported business identifier prefix: {prefix!r}")
    return f"{normalized}-{uuid4()}"


def validate_business_id(value: str, expected_prefix: str) -> str:
    """Validate a prefixed UUID without generating a replacement."""

    if not isinstance(value, str):
        raise InvalidIdentifierError("Business identifiers must be strings")
    prefix = expected_prefix.strip().upper().replace(" ", "-")
    marker = f"{prefix}-"
    if not value.startswith(marker):
        raise InvalidIdentifierError(
            f"Expected identifier prefix {prefix!r}",
            details={"value": value, "expected_prefix": prefix},
        )
    try:
        UUID(value[len(marker) :])
    except (ValueError, AttributeError) as exc:
        raise InvalidIdentifierError(f"Invalid UUID payload for {prefix}: {value!r}") from exc
    return value


def id_factory(prefix: str, identifier: str | None = None) -> str:
    """Return a validated existing identifier or create a fresh one."""

    return (
        new_business_id(prefix) if identifier is None else validate_business_id(identifier, prefix)
    )
