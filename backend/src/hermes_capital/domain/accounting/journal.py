"""Immutable journal primitives and ledger revision values."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

from hermes_capital.domain.accounting.accounts import EntrySide
from hermes_capital.domain.accounting.exceptions import (
    InvalidPostingError,
    UnbalancedTransactionError,
)
from hermes_capital.domain.common.identifiers import (
    ExperimentId,
    FundId,
    JournalLineId,
    JournalTransactionId,
    LedgerAccountId,
    LedgerRevisionId,
)
from hermes_capital.domain.common.precision import decimal_add
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.money import Money


class JournalStatus(StrEnum):
    """Lifecycle state visible for persisted journal transactions."""

    POSTED = "POSTED"


@dataclass(frozen=True, slots=True)
class JournalLine:
    """One positive debit or credit line with optional native metadata."""

    line_id: JournalLineId
    ledger_account_id: LedgerAccountId
    side: EntrySide
    accounting_amount: Money
    native_amount: Money | None = None
    account_id: str | None = None
    instrument_id: str | None = None
    quantity: Quantity | None = None
    listing_id: str | None = None
    fx_observation_reference: str | None = None
    accounting_classification: str = "UNCLASSIFIED"
    cost_basis_reference: str | None = None
    source_reference: str | None = None

    def __post_init__(self) -> None:
        if self.accounting_amount.amount <= 0:
            raise InvalidPostingError("Journal line accounting amount must be strictly positive")
        if self.native_amount is not None and self.native_amount.amount <= 0:
            raise InvalidPostingError("Journal line native amount must be strictly positive")
        if self.quantity is not None and self.quantity.value <= 0:
            raise InvalidPostingError("Journal line quantity must be strictly positive")
        if not self.accounting_classification.strip():
            raise InvalidPostingError("Journal line classification is required")

    def to_dict(self) -> dict[str, Any]:
        return {
            "line_id": str(self.line_id),
            "ledger_account_id": str(self.ledger_account_id),
            "side": self.side.value,
            "accounting_amount": self.accounting_amount.to_dict(),
            "native_amount": None if self.native_amount is None else self.native_amount.to_dict(),
            "account_id": self.account_id,
            "instrument_id": self.instrument_id,
            "quantity": None if self.quantity is None else self.quantity.to_dict(),
            "listing_id": self.listing_id,
            "fx_observation_reference": self.fx_observation_reference,
            "accounting_classification": self.accounting_classification,
            "cost_basis_reference": self.cost_basis_reference,
            "source_reference": self.source_reference,
        }


@dataclass(frozen=True, slots=True)
class JournalTransaction:
    """A posted, balanced and immutable accounting transaction."""

    transaction_id: JournalTransactionId
    experiment_id: ExperimentId
    fund_id: FundId
    event_id: str
    transaction_type: str
    accounting_currency: str
    effective_at: datetime
    recorded_at: datetime
    ledger_sequence: int
    source_type: str
    source_reference: str
    correlation_id: str
    idempotency_key: str
    accounting_policy_version: int
    description: str
    lines: tuple[JournalLine, ...]
    status: JournalStatus = JournalStatus.POSTED
    reversal_reference: str | None = None
    decision_reference: str | None = None
    order_reference: str | None = None
    execution_reference: str | None = None

    def __post_init__(self) -> None:
        if not self.transaction_type.strip() or not self.source_type.strip():
            raise InvalidPostingError("Transaction type and source type are required")
        if not self.source_reference.strip() or not self.idempotency_key.strip():
            raise InvalidPostingError("Transaction source and idempotency references are required")
        if not self.description.strip():
            raise InvalidPostingError("Transaction description is required")
        if self.ledger_sequence < 1 or self.accounting_policy_version < 1:
            raise InvalidPostingError("Ledger sequence and policy version must be positive")
        if len(self.lines) < 2:
            raise InvalidPostingError("A journal transaction needs at least two lines")
        effective = ensure_aware_utc(self.effective_at)
        recorded = ensure_aware_utc(self.recorded_at)
        if recorded < effective:
            raise InvalidPostingError("Recorded time cannot precede effective time")
        currency = self.accounting_currency.strip().upper()
        if len(currency) != 3 or not currency.isalpha() or not currency.isascii():
            raise InvalidPostingError("Accounting currency must be a three-letter code")
        if any(line.accounting_amount.currency != currency for line in self.lines):
            raise InvalidPostingError("All journal lines must use the accounting currency")
        object.__setattr__(self, "effective_at", effective)
        object.__setattr__(self, "recorded_at", recorded)
        object.__setattr__(self, "accounting_currency", currency)
        object.__setattr__(self, "lines", tuple(self.lines))
        self.validate_balanced()

    @property
    def debit_total(self) -> Money:
        return self._total_for(EntrySide.DEBIT)

    @property
    def credit_total(self) -> Money:
        return self._total_for(EntrySide.CREDIT)

    def _total_for(self, side: EntrySide) -> Money:
        total = Money.zero(self.accounting_currency)
        for line in self.lines:
            if line.side is side:
                total = Money(
                    decimal_add(total.amount, line.accounting_amount.amount),
                    self.accounting_currency,
                )
        return total

    def validate_balanced(self) -> None:
        if self.debit_total.amount != self.credit_total.amount:
            raise UnbalancedTransactionError(
                "Journal transaction is not balanced",
                details={
                    "transaction_id": str(self.transaction_id),
                    "debit": str(self.debit_total.amount),
                    "credit": str(self.credit_total.amount),
                },
            )

    def reversed_lines(self) -> tuple[JournalLine, ...]:
        """Return compensating lines with debit and credit sides exchanged."""

        return tuple(
            JournalLine(
                line_id=line.line_id,
                ledger_account_id=line.ledger_account_id,
                side=EntrySide.CREDIT if line.side is EntrySide.DEBIT else EntrySide.DEBIT,
                accounting_amount=line.accounting_amount,
                native_amount=line.native_amount,
                account_id=line.account_id,
                instrument_id=line.instrument_id,
                quantity=line.quantity,
                listing_id=line.listing_id,
                fx_observation_reference=line.fx_observation_reference,
                accounting_classification=f"REVERSAL_{line.accounting_classification}",
                cost_basis_reference=line.cost_basis_reference,
                source_reference=line.source_reference,
            )
            for line in self.lines
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "transaction_id": str(self.transaction_id),
            "experiment_id": str(self.experiment_id),
            "fund_id": str(self.fund_id),
            "event_id": self.event_id,
            "transaction_type": self.transaction_type,
            "accounting_currency": self.accounting_currency,
            "effective_at": self.effective_at.isoformat().replace("+00:00", "Z"),
            "recorded_at": self.recorded_at.isoformat().replace("+00:00", "Z"),
            "ledger_sequence": self.ledger_sequence,
            "source_type": self.source_type,
            "source_reference": self.source_reference,
            "correlation_id": self.correlation_id,
            "idempotency_key": self.idempotency_key,
            "accounting_policy_version": self.accounting_policy_version,
            "description": self.description,
            "status": self.status.value,
            "reversal_reference": self.reversal_reference,
            "decision_reference": self.decision_reference,
            "order_reference": self.order_reference,
            "execution_reference": self.execution_reference,
            "lines": [line.to_dict() for line in self.lines],
        }


@dataclass(frozen=True, slots=True)
class LedgerRevision:
    """A deterministic append position within one fund."""

    revision_id: LedgerRevisionId
    fund_id: FundId
    sequence: int
    recorded_at: datetime
    transaction_id: JournalTransactionId | None = None
    event_id: str | None = None

    def __post_init__(self) -> None:
        if self.sequence < 1 or (self.transaction_id is None and self.event_id is None):
            raise InvalidPostingError("Ledger revisions need a positive sequence and a reference")
        object.__setattr__(self, "recorded_at", ensure_aware_utc(self.recorded_at))
