"""Explicit accounting errors for the pure domain and service boundary."""

from __future__ import annotations

from hermes_capital.domain.common.exceptions import DomainError


class AccountingError(DomainError):
    """Base class for accounting validation and integrity failures."""

    code = "ACCOUNTING_ERROR"


class UnbalancedTransactionError(AccountingError):
    """A journal transaction does not balance in accounting currency."""

    code = "UNBALANCED_TRANSACTION"


class InvalidPostingError(AccountingError):
    """A journal line or account cannot be posted."""

    code = "INVALID_POSTING"


class InsufficientCashError(AccountingError):
    """Available cash is insufficient for an operation or reservation."""

    code = "INSUFFICIENT_CASH"


class InsufficientQuantityError(AccountingError):
    """Available instrument quantity is insufficient."""

    code = "INSUFFICIENT_QUANTITY"


class InvalidReservationError(AccountingError):
    """A reservation command violates its event-state rules."""

    code = "INVALID_RESERVATION"


class ReservationExpiredError(InvalidReservationError):
    """A reservation is no longer usable at the explicit operation time."""

    code = "RESERVATION_EXPIRED"


class ReservationClosedError(InvalidReservationError):
    """A closed reservation cannot receive another event."""

    code = "RESERVATION_CLOSED"


class DuplicateExecutionError(AccountingError):
    """An execution identifier has already produced an accounting effect."""

    code = "DUPLICATE_EXECUTION"


class DuplicateCapitalContributionError(AccountingError):
    """A fund already has its unique initial capital contribution."""

    code = "DUPLICATE_CAPITAL_CONTRIBUTION"


class IdempotencyConflictError(AccountingError):
    """An idempotency key was reused with another financial command."""

    code = "IDEMPOTENCY_CONFLICT"


class UnsupportedAccountingEventError(AccountingError):
    """An event is not part of the supported M03 accounting boundary."""

    code = "UNSUPPORTED_ACCOUNTING_EVENT"


class AccountingCurrencyMismatchError(AccountingError):
    """A value cannot be used in the configured accounting currency."""

    code = "ACCOUNTING_CURRENCY_MISMATCH"


class InvalidReversalError(AccountingError):
    """A reversal request is invalid or unauthorized."""

    code = "INVALID_REVERSAL"


class DependentTransactionError(InvalidReversalError):
    """A posted event has dependent financial history and cannot be reversed."""

    code = "DEPENDENT_TRANSACTION"


class LedgerIntegrityError(AccountingError):
    """Authoritative accounting history failed an integrity check."""

    code = "LEDGER_INTEGRITY_ERROR"


class ProjectionMismatchError(LedgerIntegrityError):
    """A derived projection does not match authoritative replay."""

    code = "PROJECTION_MISMATCH"


class CostBasisError(AccountingError):
    """A cost-basis allocation cannot be made safely."""

    code = "COST_BASIS_ERROR"


class AccountingPolicyError(AccountingError):
    """An accounting policy is missing or incompatible."""

    code = "ACCOUNTING_POLICY_ERROR"


class CrossFundReferenceError(AccountingError):
    """A reference crosses fund or experiment boundaries."""

    code = "CROSS_FUND_REFERENCE"
