"""Transactional M07 corporate-action and investment-income service.

The service owns only M07 tables.  Financial effects are delegated to the
existing M03 ``LedgerService`` while both adapters share one SQLite transaction
through ``LedgerService.atomic_write``.  M04, M05 and M06 are read-only
boundaries from M07's perspective.
"""

# ruff: noqa: E501

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from typing import Any

from hermes_capital.core.clock import Clock
from hermes_capital.core.identifiers import new_identifier
from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.precision import (
    decimal_add,
    decimal_multiply,
    decimal_subtract,
    ensure_decimal,
)
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.corporate_actions import (
    ActionProvenance,
    CorporateAction,
    CorporateActionStatus,
    CorporateActionType,
    EntitlementStatus,
    FractionPolicy,
    FxEvidence,
    IncomeKind,
    ProcessingStatus,
    SupportLevel,
    WithholdingMode,
)
from hermes_capital.domain.money import Money
from hermes_capital.infrastructure.repositories.corporate_action_repository import (
    CorporateActionRepository,
)
from hermes_capital.services.accounting import (
    AccountingContext,
    DisposalCommand,
    IncomeAccrualCommand,
    IncomePaymentCommand,
    LedgerService,
    QuantityAdjustmentCommand,
)


@dataclass(frozen=True, slots=True)
class CorporateActionResult:
    """Stable JSON-compatible outcome of one M07 command."""

    operation_type: str
    status: ProcessingStatus | str
    action_id: str
    revision: int
    support_level: SupportLevel | str
    processing_id: str | None = None
    entitlement_id: str | None = None
    payment_id: str | None = None
    ledger_transaction_id: str | None = None
    idempotent_replay: bool = False
    details: dict[str, Any] | None = None
    issues: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        status = (
            self.status.value if isinstance(self.status, ProcessingStatus) else str(self.status)
        )
        support_level = (
            self.support_level.value
            if isinstance(self.support_level, SupportLevel)
            else str(self.support_level)
        )
        return {
            "operation_type": self.operation_type,
            "status": status,
            "action_id": self.action_id,
            "revision": self.revision,
            "support_level": support_level,
            "processing_id": self.processing_id,
            "entitlement_id": self.entitlement_id,
            "payment_id": self.payment_id,
            "ledger_transaction_id": self.ledger_transaction_id,
            "idempotent_replay": self.idempotent_replay,
            "details": self.details or {},
            "issues": list(self.issues),
        }


@dataclass(frozen=True, slots=True)
class CorporateActionReconciliation:
    """Read-only M07/M03 consistency report."""

    status: str
    fund_id: str
    counts: dict[str, int]
    checks: tuple[dict[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "fund_id": self.fund_id,
            "counts": self.counts,
            "checks": list(self.checks),
        }


class CorporateActionService:
    """Append-only M07 authority for rights, distributions and splits."""

    def __init__(
        self,
        ledger: LedgerService,
        clock: Clock,
        *,
        failure_injector: Callable[[str], None] | None = None,
    ) -> None:
        self.ledger = ledger
        self.clock = clock
        self.failure_injector = failure_injector

    @contextmanager
    def _atomic(self) -> Iterator[CorporateActionRepository]:
        with self.ledger.atomic_write() as connection:
            yield CorporateActionRepository(connection)

    def announce(self, action: CorporateAction) -> CorporateActionResult:
        """Persist an announcement or a new immutable revision idempotently."""

        normalized = self._normalize_revision(action)
        payload = normalized.to_dict()
        payload_hash = _hash(payload)
        with self._atomic() as repository:
            existing = repository.revision(normalized.action_id, normalized.revision)
            if existing is not None:
                if str(existing["payload_hash"]) != payload_hash:
                    raise InvariantViolation(
                        "Corporate-action revision identity was reused with another payload"
                    )
                return self._result_from_existing_revision(normalized, idempotent=True)
            current = repository.current(normalized.action_id)
            if current is not None and normalized.revision != int(current["revision"]) + 1:
                raise InvariantViolation("Corporate-action revisions must be appended sequentially")
            repository.insert_revision(self._revision_values(normalized, payload_hash, payload))
            return CorporateActionResult(
                "ANNOUNCE",
                normalized.status.value,
                normalized.action_id,
                normalized.revision,
                normalized.support_level,
                details={"payload_hash": payload_hash},
            )

    def revise(self, action: CorporateAction) -> CorporateActionResult:
        """Append a revised announcement; the caller supplies the full payload."""

        if action.revision < 2:
            raise InvariantViolation("A revision must have revision number two or higher")
        return self.announce(action)

    def cancel(
        self, action_id: str, *, source_reference: str = "m07-cancellation"
    ) -> CorporateActionResult:
        """Append a cancellation rather than mutating an earlier revision."""

        now = ensure_aware_utc(self.clock.now())
        with self._atomic() as repository:
            row = repository.current(action_id)
            if row is None:
                raise InvariantViolation("Cannot cancel an unknown corporate action")
            action = self._action_from_row(row)
            if action.status is CorporateActionStatus.CANCELLED:
                return CorporateActionResult(
                    "CANCEL",
                    action.status.value,
                    action.action_id,
                    action.revision,
                    action.support_level,
                    idempotent_replay=True,
                    details={"already_cancelled": True},
                )
            provenance = ActionProvenance(
                source=action.provenance.source,
                source_reference=f"{source_reference}:{action_id}:r{action.revision + 1}",
                observed_at=now,
                published_at=now,
                provider_revision=action.provenance.provider_revision,
            )
            cancelled = self._replace_action(
                action,
                revision=action.revision + 1,
                status=CorporateActionStatus.CANCELLED,
                announcement_at=now,
                known_at=now,
                system_available_at=now,
                recorded_at=now,
                processed_at=None,
                provenance=provenance,
            )
            payload = cancelled.to_dict()
            payload_hash = _hash(payload)
            repository.insert_revision(self._revision_values(cancelled, payload_hash, payload))
            return CorporateActionResult(
                "CANCEL",
                cancelled.status.value,
                cancelled.action_id,
                cancelled.revision,
                cancelled.support_level,
                details={"previous_revision": action.revision},
            )

    def process_income(
        self,
        action_id: str,
        context: AccountingContext,
        *,
        fx: FxEvidence | None = None,
        idempotency_key: str | None = None,
    ) -> CorporateActionResult:
        """Accrue one historical dividend/distribution right exactly once."""

        operation = "INCOME_ACCRUAL"
        with self._atomic() as repository:
            row = repository.current(action_id)
            if row is None:
                raise InvariantViolation("Unknown corporate action")
            action = self._action_from_row(row)
            key = idempotency_key or self._default_key(operation, action, context)
            payload = {
                "operation": operation,
                "action": action.to_dict(),
                "fund_id": str(context.fund_id),
                "account_id": str(context.account_id),
                "fx": None if fx is None else fx.to_dict(),
            }
            payload_hash = _hash(payload)
            previous = repository.processing_by_key(
                str(context.fund_id),
                str(context.account_id),
                action.action_id,
                action.revision,
                operation,
                key,
            )
            if previous is not None:
                if str(previous["payload_hash"]) != payload_hash:
                    raise InvariantViolation(
                        "M07 idempotency key was reused with a different income payload"
                    )
                return self._result_from_processing(previous, idempotent=True)
            existing_entitlement = repository.entitlement(
                str(context.fund_id), str(context.account_id), action.action_id, action.revision
            )
            if existing_entitlement is not None:
                return self._result_from_entitlement(existing_entitlement, action, idempotent=True)
            review = self._income_precheck(action, fx)
            if review is not None:
                return self._record_review(
                    repository, action, context, operation, key, payload_hash, review
                )
            prior_entitlements = [
                entitlement
                for entitlement in repository.entitlements(
                    str(context.fund_id), str(context.account_id)
                )
                if str(entitlement["action_id"]) == action.action_id
                and int(entitlement["revision"]) < action.revision
            ]
            if prior_entitlements:
                return self._record_review(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    payload_hash,
                    "A prior action revision has an accrued entitlement; controlled correction is required",
                )
            rights_date = action.rights_date
            if rights_date is None or ensure_aware_utc(self.clock.now()) < rights_date:
                return self._record_review(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    payload_hash,
                    "The rights date is not yet effective; no anticipation is allowed",
                    status=ProcessingStatus.BLOCKED,
                )
            projection = self.ledger.replay_as_of(str(context.fund_id), rights_date)
            quantity = projection.quantity(
                str(context.account_id), action.instrument_id, action.listing_id
            )
            if quantity.is_zero:
                result = CorporateActionResult(
                    operation,
                    ProcessingStatus.NO_RIGHTS,
                    action.action_id,
                    action.revision,
                    action.support_level,
                    details={"rights_as_of": _timestamp(rights_date), "holding_quantity": "0"},
                )
                self._insert_processing(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    payload_hash,
                    result,
                    ledger_transaction_id=None,
                )
                return result
            gross, withholding, net = action.income_totals(quantity.value)
            accounting_gross, accounting_withholding, accounting_net, fx_reference = (
                self._accounting_income_amounts(action, gross, withholding, net, fx)
            )
            source_reference = self._source_reference("income", action, context, suffix=key[-24:])
            ledger_result = self.ledger.apply_income_accrual(
                IncomeAccrualCommand(
                    context=context,
                    instrument_id=action.instrument_id,
                    listing_id=action.listing_id,
                    instrument_class=action.instrument_class,
                    holding_quantity=quantity,
                    gross_amount=gross,
                    withholding_amount=withholding,
                    accounting_gross=accounting_gross,
                    accounting_withholding=accounting_withholding,
                    effective_at=rights_date,
                    idempotency_key=key,
                    source_reference=source_reference,
                    income_kind=(action.income_kind or IncomeKind.ORDINARY).value,
                    fx_observation_reference=fx_reference,
                )
            )
            self._maybe_fail("after_m03_income_accrual")
            entitlement_id = new_identifier("M07_ENTITLEMENT")
            recorded_at = ensure_aware_utc(self.clock.now())
            repository.insert_entitlement(
                {
                    "entitlement_id": entitlement_id,
                    "action_id": action.action_id,
                    "revision": action.revision,
                    "fund_id": str(context.fund_id),
                    "account_id": str(context.account_id),
                    "instrument_id": action.instrument_id,
                    "listing_id": action.listing_id,
                    "rights_as_of": _timestamp(rights_date),
                    "holding_quantity_text": str(quantity.value),
                    "gross_amount_text": str(gross.amount),
                    "withholding_amount_text": str(withholding.amount),
                    "net_amount_text": str(net.amount),
                    "currency": gross.currency,
                    "accounting_gross_text": str(accounting_gross.amount),
                    "accounting_withholding_text": str(accounting_withholding.amount),
                    "accounting_net_text": str(accounting_net.amount),
                    "fx_observation_reference": fx_reference,
                    "status": EntitlementStatus.ACCRUED.value,
                    "accrual_transaction_id": ledger_result.transaction_id,
                    "recorded_at": _timestamp(recorded_at),
                }
            )
            result = CorporateActionResult(
                operation,
                ProcessingStatus.COMPLETE,
                action.action_id,
                action.revision,
                action.support_level,
                entitlement_id=entitlement_id,
                ledger_transaction_id=ledger_result.transaction_id,
                details={
                    "rights_as_of": _timestamp(rights_date),
                    "holding_quantity": str(quantity.value),
                    "gross": str(gross.amount),
                    "withholding": str(withholding.amount),
                    "net": str(net.amount),
                    "currency": gross.currency,
                    "accounting_gross": str(accounting_gross.amount),
                    "accounting_withholding": str(accounting_withholding.amount),
                    "accounting_net": str(accounting_net.amount),
                    "fx_observation_reference": fx_reference,
                },
            )
            self._insert_processing(
                repository,
                action,
                context,
                operation,
                key,
                payload_hash,
                result,
                ledger_transaction_id=ledger_result.transaction_id,
            )
            return result

    def pay_income(
        self,
        entitlement_id: str,
        context: AccountingContext,
        *,
        fx: FxEvidence | None = None,
        idempotency_key: str | None = None,
    ) -> CorporateActionResult:
        """Settle an accrued right only when its payment date is reached."""

        operation = "INCOME_PAYMENT"
        with self._atomic() as repository:
            entitlement = repository.entitlement_by_id(entitlement_id)
            if entitlement is None:
                raise InvariantViolation("Unknown M07 entitlement")
            if str(entitlement["fund_id"]) != str(context.fund_id) or str(
                entitlement["account_id"]
            ) != str(context.account_id):
                raise InvariantViolation("Entitlement belongs to another fund or account")
            action_row = repository.revision(
                str(entitlement["action_id"]), int(entitlement["revision"])
            )
            if action_row is None:
                raise InvariantViolation("Entitlement action revision is missing")
            action = self._action_from_row(action_row)
            key = idempotency_key or f"m07:payment:{entitlement_id}"
            previous = repository.payment_by_key(entitlement_id, key)
            payments = repository.payments(entitlement_id)
            if previous is None and payments:
                paid_accounting = Decimal("0")
                for payment in payments:
                    paid_accounting = decimal_add(
                        paid_accounting,
                        _decimal(payment["accounting_amount_text"], "accounting_payment"),
                    )
                entitlement_accounting_net = _decimal(
                    entitlement["accounting_net_text"], "accounting_net"
                )
                if paid_accounting >= entitlement_accounting_net:
                    previous = payments[-1]
                elif paid_accounting > 0:
                    return self._record_review(
                        repository,
                        action,
                        context,
                        operation,
                        key,
                        _hash({"entitlement_id": entitlement_id, "operation": operation}),
                        "Partial income settlement requires controlled review",
                    )
            if previous is not None:
                return CorporateActionResult(
                    operation,
                    str(previous["status"]),
                    action.action_id,
                    action.revision,
                    action.support_level,
                    payment_id=str(previous["payment_id"]),
                    entitlement_id=entitlement_id,
                    ledger_transaction_id=str(previous["ledger_transaction_id"]),
                    idempotent_replay=True,
                    details={
                        "settlement": str(previous["settlement_amount_text"]),
                        "accounting": str(previous["accounting_amount_text"]),
                        "currency": str(previous["currency"]),
                        "fx_observation_reference": previous["fx_observation_reference"],
                    },
                )
            if action.status is CorporateActionStatus.CANCELLED:
                return self._record_review(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    _hash({"entitlement_id": entitlement_id, "operation": operation}),
                    "A cancelled action cannot be paid automatically",
                )
            current = repository.current(action.action_id)
            if current is not None and int(current["revision"]) != action.revision:
                return self._record_review(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    _hash({"entitlement_id": entitlement_id, "operation": operation}),
                    "Payment is blocked while a newer action revision exists",
                )
            if action.payment_date is None:
                return self._record_review(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    _hash({"entitlement_id": entitlement_id, "operation": operation}),
                    "Payment date is not documented",
                )
            now = ensure_aware_utc(self.clock.now())
            if now < action.payment_date:
                return self._record_review(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    _hash({"entitlement_id": entitlement_id, "operation": operation}),
                    "Payment date is in the future; no anticipation is allowed",
                    status=ProcessingStatus.BLOCKED,
                )
            gross_currency = str(entitlement["currency"])
            settlement = Money(
                _decimal(entitlement["net_amount_text"], "net_amount"), gross_currency
            )
            accounting = Money(
                _decimal(entitlement["accounting_net_text"], "accounting_net"), "EUR"
            )
            fx_reference: str | None = None
            if settlement.currency != "EUR":
                issue = self._validate_fx(fx, action, now)
                if issue is not None:
                    return self._record_review(
                        repository,
                        action,
                        context,
                        operation,
                        key,
                        _hash({"entitlement_id": entitlement_id, "operation": operation}),
                        issue,
                    )
                assert fx is not None
                converted = fx.convert(settlement, "EUR")
                accounting = converted
                fx_reference = fx.reference
            source_reference = self._source_reference("payment", action, context, suffix=key[-24:])
            ledger_result = self.ledger.apply_income_payment(
                IncomePaymentCommand(
                    context=context,
                    settlement_amount=settlement,
                    accounting_amount=accounting,
                    effective_at=action.payment_date,
                    idempotency_key=key,
                    source_reference=source_reference,
                    fx_observation_reference=fx_reference,
                )
            )
            self._maybe_fail("after_m03_income_payment")
            payment_id = new_identifier("M07_PAYMENT")
            repository.insert_payment(
                {
                    "payment_id": payment_id,
                    "entitlement_id": entitlement_id,
                    "action_id": action.action_id,
                    "revision": action.revision,
                    "fund_id": str(context.fund_id),
                    "account_id": str(context.account_id),
                    "settlement_amount_text": str(settlement.amount),
                    "accounting_amount_text": str(accounting.amount),
                    "currency": settlement.currency,
                    "fx_observation_reference": fx_reference,
                    "status": EntitlementStatus.PAID.value,
                    "ledger_transaction_id": str(ledger_result.transaction_id),
                    "idempotency_key": key,
                    "paid_at": _timestamp(now),
                    "recorded_at": _timestamp(now),
                }
            )
            return CorporateActionResult(
                operation,
                ProcessingStatus.COMPLETE,
                action.action_id,
                action.revision,
                action.support_level,
                payment_id=payment_id,
                entitlement_id=entitlement_id,
                ledger_transaction_id=ledger_result.transaction_id,
                details={
                    "settlement": str(settlement.amount),
                    "accounting": str(accounting.amount),
                    "currency": settlement.currency,
                    "fx_observation_reference": fx_reference,
                },
            )

    def process_split(
        self,
        action_id: str,
        context: AccountingContext,
        *,
        fx: FxEvidence | None = None,
        idempotency_key: str | None = None,
    ) -> CorporateActionResult:
        """Apply an exact split or reverse split, optionally settling CIL."""

        operation = "QUANTITY_ADJUSTMENT"
        with self._atomic() as repository:
            row = repository.current(action_id)
            if row is None:
                raise InvariantViolation("Unknown corporate action")
            action = self._action_from_row(row)
            key = idempotency_key or self._default_key(operation, action, context)
            payload = {
                "operation": operation,
                "action": action.to_dict(),
                "fund_id": str(context.fund_id),
                "account_id": str(context.account_id),
                "fx": None if fx is None else fx.to_dict(),
            }
            payload_hash = _hash(payload)
            previous = repository.processing_by_key(
                str(context.fund_id),
                str(context.account_id),
                action.action_id,
                action.revision,
                operation,
                key,
            )
            if previous is not None:
                if str(previous["payload_hash"]) != payload_hash:
                    raise InvariantViolation(
                        "M07 idempotency key was reused with a different split payload"
                    )
                return self._result_from_processing(previous, idempotent=True)
            review = self._split_precheck(action)
            if review is not None:
                return self._record_review(
                    repository, action, context, operation, key, payload_hash, review
                )
            prior_processing = repository.processing_history(
                str(context.fund_id),
                str(context.account_id),
                action.action_id,
                operation,
                action.revision,
            )
            if any(
                str(item["status"]) == ProcessingStatus.COMPLETE.value
                and item["ledger_transaction_id"] is not None
                for item in prior_processing
            ):
                return self._record_review(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    payload_hash,
                    "A prior action revision changed quantity; controlled correction is required",
                )
            assert action.effective_at is not None
            now = ensure_aware_utc(self.clock.now())
            if now < action.effective_at:
                return self._record_review(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    payload_hash,
                    "Effective date is in the future; no anticipation is allowed",
                    status=ProcessingStatus.BLOCKED,
                )
            projection = self.ledger.replay(str(context.fund_id))
            quantity_before = projection.quantity(
                str(context.account_id), action.instrument_id, action.listing_id
            )
            if quantity_before.is_zero:
                result = CorporateActionResult(
                    operation,
                    ProcessingStatus.NO_RIGHTS,
                    action.action_id,
                    action.revision,
                    action.support_level,
                    details={"quantity_before": "0"},
                )
                self._insert_processing(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    payload_hash,
                    result,
                    ledger_transaction_id=None,
                )
                return result
            target_after, fraction = action.split_quantities(quantity_before.value)
            full_after = decimal_add(target_after, fraction)
            if fraction != 0 and action.fraction_policy is FractionPolicy.NOT_APPLICABLE:
                return self._record_review(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    payload_hash,
                    "The split creates a fraction but no fraction policy is documented",
                )
            if fraction != 0 and action.fraction_policy is FractionPolicy.REVIEW_REQUIRED:
                return self._record_review(
                    repository,
                    action,
                    context,
                    operation,
                    key,
                    payload_hash,
                    "Fractional result is explicitly assigned to review",
                )
            cil_terms: tuple[Money, Money, Money, str | None] | None = None
            cost_basis_ratio: tuple[Decimal, Decimal] | None = None
            if fraction != 0 and action.fraction_policy is FractionPolicy.CASH_IN_LIEU:
                if action.cash_in_lieu_price is None:
                    return self._record_review(
                        repository,
                        action,
                        context,
                        operation,
                        key,
                        payload_hash,
                        "Cash-in-lieu requires an explicit price; no price is invented",
                    )
                price = action.cash_in_lieu_price
                gross = Money(decimal_multiply(price.amount, fraction), price.currency)
                accounting_gross = gross if gross.currency == "EUR" else None
                fx_reference: str | None = None
                if gross.currency != "EUR":
                    issue = self._validate_fx(fx, action, now, amount=gross)
                    if issue is not None:
                        return self._record_review(
                            repository,
                            action,
                            context,
                            operation,
                            key,
                            payload_hash,
                            issue,
                        )
                    assert fx is not None
                    accounting_gross = fx.convert(gross, "EUR")
                    fx_reference = fx.reference
                assert accounting_gross is not None
                assert action.ratio_numerator is not None
                assert action.ratio_denominator is not None
                exact_after = (
                    Fraction(quantity_before.value)
                    * Fraction(action.ratio_numerator)
                    / Fraction(action.ratio_denominator)
                )
                exact_fraction = exact_after - (exact_after.numerator // exact_after.denominator)
                allocation = exact_fraction / exact_after
                cost_basis_ratio = (
                    Decimal(allocation.numerator),
                    Decimal(allocation.denominator),
                )
                cil_terms = (price, gross, accounting_gross, fx_reference)
            quantity_after = full_after
            adjustment_source = self._source_reference("split", action, context, suffix=key[-24:])
            ledger_result = self.ledger.apply_quantity_adjustment(
                QuantityAdjustmentCommand(
                    context=context,
                    instrument_id=action.instrument_id,
                    listing_id=action.listing_id,
                    instrument_class=action.instrument_class,
                    quantity_before=quantity_before,
                    quantity_after=Quantity(quantity_after),
                    effective_at=action.effective_at,
                    idempotency_key=key,
                    source_reference=adjustment_source,
                    ratio_numerator=action.ratio_numerator or Decimal("1"),
                    ratio_denominator=action.ratio_denominator or Decimal("1"),
                )
            )
            cil_result: dict[str, Any] | None = None
            if cil_terms is not None:
                price, gross, accounting_gross, fx_reference = cil_terms
                cil_key = f"{key}:cil"
                cil = self.ledger.apply_disposal(
                    DisposalCommand(
                        context=context,
                        execution_id=f"{adjustment_source}:CIL",
                        instrument_id=action.instrument_id,
                        listing_id=action.listing_id,
                        instrument_class=action.instrument_class,
                        quantity=Quantity(fraction),
                        execution_price=price,
                        gross_consideration=gross,
                        commission=Money.zero("EUR"),
                        effective_at=action.effective_at,
                        idempotency_key=cil_key,
                        source_reference=f"{adjustment_source}:CIL",
                        accounting_consideration=accounting_gross,
                        fx_observation_reference=fx_reference,
                        cost_basis_allocation_numerator=(
                            None if cost_basis_ratio is None else cost_basis_ratio[0]
                        ),
                        cost_basis_allocation_denominator=(
                            None if cost_basis_ratio is None else cost_basis_ratio[1]
                        ),
                    )
                )
                cil_result = cil.to_dict()
            self._maybe_fail("after_m03_quantity_adjustment")
            result = CorporateActionResult(
                operation,
                ProcessingStatus.COMPLETE,
                action.action_id,
                action.revision,
                action.support_level,
                ledger_transaction_id=ledger_result.transaction_id,
                details={
                    "quantity_before": str(quantity_before.value),
                    "exact_quantity_after": str(full_after),
                    "quantity_after": str(
                        target_after
                        if action.fraction_policy is FractionPolicy.CASH_IN_LIEU
                        else full_after
                    ),
                    "fraction_cash_settled": str(
                        fraction
                        if action.fraction_policy is FractionPolicy.CASH_IN_LIEU
                        else Decimal("0")
                    ),
                    "historical_cost_preserved": True,
                    "cash_in_lieu": cil_result,
                },
            )
            self._insert_processing(
                repository,
                action,
                context,
                operation,
                key,
                payload_hash,
                result,
                ledger_transaction_id=ledger_result.transaction_id,
            )
            return result

    def actions(self, *, instrument_id: str | None = None) -> list[dict[str, Any]]:
        with self.ledger._read() as connection_repository:  # noqa: SLF001
            repository = CorporateActionRepository(connection_repository.connection)
            return repository.all_current(instrument_id=instrument_id)

    def revisions(self, action_id: str) -> list[dict[str, Any]]:
        with self.ledger._read() as connection_repository:  # noqa: SLF001
            repository = CorporateActionRepository(connection_repository.connection)
            return repository.revisions(action_id)

    def entitlements(self, fund_id: str, account_id: str | None = None) -> list[dict[str, Any]]:
        with self.ledger._read() as connection_repository:  # noqa: SLF001
            repository = CorporateActionRepository(connection_repository.connection)
            return repository.entitlements(fund_id, account_id)

    def reconcile(self, fund_id: str) -> CorporateActionReconciliation:
        with self.ledger._read() as connection_repository:  # noqa: SLF001
            repository = CorporateActionRepository(connection_repository.connection)
            checks: list[dict[str, Any]] = []
            failures = 0
            revisions = repository.many(
                "SELECT * FROM corporate_action_revisions ORDER BY action_id, revision"
            )
            hash_ok = all(
                _hash(json.loads(str(row["payload_json"]))) == str(row["payload_hash"])
                for row in revisions
            )
            checks.append(
                self._check(
                    "revision_payload_hash", hash_ok, "Every M07 payload hash replays exactly"
                )
            )
            failures += not hash_ok
            entitlements = repository.entitlements(fund_id)
            entitlement_ok = True
            for row in entitlements:
                gross = _decimal(row["gross_amount_text"], "gross_amount")
                withholding = _decimal(row["withholding_amount_text"], "withholding_amount")
                net = _decimal(row["net_amount_text"], "net_amount")
                if (
                    gross < 0
                    or withholding < 0
                    or withholding > gross
                    or net != decimal_subtract(gross, withholding)
                ):
                    entitlement_ok = False
                    break
            checks.append(
                self._check(
                    "entitlement_arithmetic",
                    entitlement_ok,
                    "Gross, withholding and net rights remain exact",
                )
            )
            failures += not entitlement_ok
            payment_ok = True
            for entitlement in entitlements:
                paid = Decimal("0")
                for payment in repository.payments(str(entitlement["entitlement_id"])):
                    paid = decimal_add(
                        paid,
                        _decimal(payment["accounting_amount_text"], "accounting_payment"),
                    )
                if paid > _decimal(entitlement["accounting_net_text"], "accounting_net"):
                    payment_ok = False
                    break
            checks.append(
                self._check(
                    "payment_not_over_settled", payment_ok, "Payments never exceed the entitlement"
                )
            )
            failures += not payment_ok
            m03 = self.ledger.reconcile(fund_id)
            m03_ok = m03.status.value == "PASS"
            checks.append(
                self._check("m03_reconciliation", m03_ok, "M03 remains the accounting authority")
            )
            failures += not m03_ok
            counts = repository.counts()
            return CorporateActionReconciliation(
                "FAIL" if failures else "PASS",
                fund_id,
                counts,
                tuple(checks),
            )

    def _income_precheck(self, action: CorporateAction, fx: FxEvidence | None) -> str | None:
        if not action.is_income:
            return "Only dividend and distribution actions can create an income entitlement"
        if action.status is CorporateActionStatus.CANCELLED:
            return "A cancelled corporate action cannot be accrued"
        if action.instrument_class.strip().upper().startswith("CRYPTO"):
            return "Crypto income is detection/review only in M07"
        if action.withholding_mode is WithholdingMode.UNKNOWN:
            return "Withholding treatment is not documented; no tax rule is inferred"
        if action.support_level is SupportLevel.DETECTION_REVIEW:
            return "Income action lacks sufficient verified terms or has a crypto instrument"
        if (
            action.gross_amount_per_unit is not None
            and action.gross_amount_per_unit.currency != "EUR"
        ):
            return self._validate_fx(fx, action, ensure_aware_utc(self.clock.now()))
        return None

    def _split_precheck(self, action: CorporateAction) -> str | None:
        if not action.is_split:
            return "Only split and reverse-split actions can change quantity automatically"
        if action.status is CorporateActionStatus.CANCELLED:
            return "A cancelled corporate action cannot change quantity"
        if action.support_level is SupportLevel.DETECTION_REVIEW:
            return "This corporate action is detection/review only"
        if action.instrument_class.strip().upper().startswith("CRYPTO"):
            return "Crypto forks and migrations are detection/review only"
        if action.effective_at is None:
            return "Split effective_at is not documented"
        return None

    def _accounting_income_amounts(
        self,
        action: CorporateAction,
        gross: Money,
        withholding: Money,
        net: Money,
        fx: FxEvidence | None,
    ) -> tuple[Money, Money, Money, str | None]:
        if gross.currency == "EUR":
            return (
                Money(gross.amount, "EUR"),
                Money(withholding.amount, "EUR"),
                Money(net.amount, "EUR"),
                None,
            )
        issue = self._validate_fx(fx, action, ensure_aware_utc(self.clock.now()))
        if issue is not None:
            raise InvariantViolation(issue)
        assert fx is not None
        gross_eur = fx.convert(gross, "EUR")
        withholding_eur = fx.convert(withholding, "EUR")
        net_eur = Money(
            decimal_subtract(gross_eur.amount, withholding_eur.amount),
            "EUR",
        )
        if (
            net_eur.amount < 0
            or decimal_add(withholding_eur.amount, net_eur.amount) != gross_eur.amount
        ):
            raise InvariantViolation("FX conversion does not preserve gross = withholding + net")
        return gross_eur, withholding_eur, net_eur, fx.reference

    def _validate_fx(
        self,
        fx: FxEvidence | None,
        action: CorporateAction,
        now: datetime,
        *,
        amount: Money | None = None,
    ) -> str | None:
        if fx is None:
            return "Foreign-currency operation requires explicit FX evidence"
        amount_to_validate = amount or action.gross_amount_per_unit
        if amount_to_validate is not None and amount_to_validate.currency != "EUR":
            try:
                fx.convert(amount_to_validate, "EUR")
            except InvariantViolation as exc:
                return str(exc)
        if fx.available_at > now:
            return "FX evidence is not yet available at the processing clock"
        if fx.available_at > action.system_available_at:
            return "FX evidence was not available at the action knowledge boundary"
        return None

    def _record_review(
        self,
        repository: CorporateActionRepository,
        action: CorporateAction,
        context: AccountingContext,
        operation: str,
        key: str,
        payload_hash: str,
        reason: str,
        *,
        status: ProcessingStatus = ProcessingStatus.REVIEW_REQUIRED,
    ) -> CorporateActionResult:
        result = CorporateActionResult(
            operation,
            status,
            action.action_id,
            action.revision,
            action.support_level,
            details={"reason": reason},
            issues=(reason,),
        )
        self._insert_processing(
            repository, action, context, operation, key, payload_hash, result, None
        )
        return result

    def _insert_processing(
        self,
        repository: CorporateActionRepository,
        action: CorporateAction,
        context: AccountingContext,
        operation: str,
        key: str,
        payload_hash: str,
        result: CorporateActionResult,
        ledger_transaction_id: str | None,
    ) -> None:
        now = ensure_aware_utc(self.clock.now())
        repository.insert_processing(
            {
                "processing_id": new_identifier("M07_PROCESSING"),
                "action_id": action.action_id,
                "revision": action.revision,
                "fund_id": str(context.fund_id),
                "account_id": str(context.account_id),
                "operation_type": operation,
                "status": result.status.value
                if isinstance(result.status, ProcessingStatus)
                else result.status,
                "idempotency_key": key,
                "payload_hash": payload_hash,
                "ledger_transaction_id": ledger_transaction_id,
                "result_json": json.dumps(
                    result.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ),
                "error_code": "REVIEW_REQUIRED"
                if result.status == ProcessingStatus.REVIEW_REQUIRED
                else None,
                "error_message": (result.issues[0] if result.issues else None),
                "processed_at": _timestamp(now),
                "recorded_at": _timestamp(now),
            }
        )

    def _result_from_processing(
        self, row: dict[str, Any], *, idempotent: bool
    ) -> CorporateActionResult:
        payload = json.loads(str(row["result_json"]))
        status = str(payload.get("status", row["status"]))
        support = str(payload.get("support_level", SupportLevel.DETECTION_REVIEW.value))
        return CorporateActionResult(
            str(payload.get("operation_type", row["operation_type"])),
            status,
            str(payload["action_id"]),
            int(payload["revision"]),
            support,
            processing_id=str(row["processing_id"]),
            entitlement_id=payload.get("entitlement_id"),
            payment_id=payload.get("payment_id"),
            ledger_transaction_id=payload.get("ledger_transaction_id"),
            idempotent_replay=idempotent,
            details=payload.get("details"),
            issues=tuple(payload.get("issues", [])),
        )

    def _result_from_existing_revision(
        self, action: CorporateAction, *, idempotent: bool
    ) -> CorporateActionResult:
        return CorporateActionResult(
            "ANNOUNCE",
            action.status.value,
            action.action_id,
            action.revision,
            action.support_level,
            idempotent_replay=idempotent,
        )

    def _result_from_entitlement(
        self, row: dict[str, Any], action: CorporateAction, *, idempotent: bool
    ) -> CorporateActionResult:
        return CorporateActionResult(
            "INCOME_ACCRUAL",
            ProcessingStatus.COMPLETE,
            action.action_id,
            action.revision,
            action.support_level,
            entitlement_id=str(row["entitlement_id"]),
            ledger_transaction_id=row["accrual_transaction_id"],
            idempotent_replay=idempotent,
            details={
                "gross": str(row["gross_amount_text"]),
                "withholding": str(row["withholding_amount_text"]),
                "net": str(row["net_amount_text"]),
                "currency": str(row["currency"]),
            },
        )

    def _action_from_row(self, row: dict[str, Any]) -> CorporateAction:
        return _action_from_payload(json.loads(str(row["payload_json"])))

    def _revision_values(
        self, action: CorporateAction, payload_hash: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        gross = action.gross_amount_per_unit
        withholding = action.withholding_amount_per_unit
        cil = action.cash_in_lieu_price
        return {
            "action_id": action.action_id,
            "revision": action.revision,
            "instrument_id": action.instrument_id,
            "listing_id": action.listing_id,
            "instrument_class": action.instrument_class,
            "action_type": action.action_type.value,
            "status": action.status.value,
            "support_level": action.support_level.value,
            "announcement_at": _timestamp(action.announcement_at),
            "ex_date": _optional_timestamp(action.ex_date),
            "record_date": _optional_timestamp(action.record_date),
            "payment_date": _optional_timestamp(action.payment_date),
            "effective_at": _optional_timestamp(action.effective_at),
            "known_at": _timestamp(action.known_at),
            "system_available_at": _timestamp(action.system_available_at),
            "processed_at": _optional_timestamp(action.processed_at),
            "recorded_at": _timestamp(action.recorded_at),
            "income_kind": None if action.income_kind is None else action.income_kind.value,
            "gross_amount_text": None if gross is None else str(gross.amount),
            "gross_currency": None if gross is None else gross.currency,
            "withholding_mode": action.withholding_mode.value,
            "withholding_amount_text": None if withholding is None else str(withholding.amount),
            "withholding_currency": None if withholding is None else withholding.currency,
            "withholding_rate_text": None
            if action.withholding_rate is None
            else str(action.withholding_rate),
            "fraction_policy": action.fraction_policy.value,
            "cash_in_lieu_price_text": None if cil is None else str(cil.amount),
            "cash_in_lieu_currency": None if cil is None else cil.currency,
            "ratio_numerator_text": None
            if action.ratio_numerator is None
            else str(action.ratio_numerator),
            "ratio_denominator_text": None
            if action.ratio_denominator is None
            else str(action.ratio_denominator),
            "new_instrument_id": action.new_instrument_id,
            "new_listing_id": action.new_listing_id,
            "source": action.provenance.source,
            "source_reference": action.provenance.source_reference,
            "provenance_observed_at": _timestamp(action.provenance.observed_at),
            "provenance_published_at": _optional_timestamp(action.provenance.published_at),
            "provider_revision": action.provenance.provider_revision,
            "payload_hash": payload_hash,
            "payload_json": json.dumps(
                payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ),
        }

    def _normalize_revision(self, action: CorporateAction) -> CorporateAction:
        if action.revision > 1 and action.status is CorporateActionStatus.ANNOUNCED:
            return self._replace_action(action, status=CorporateActionStatus.REVISED)
        return action

    @staticmethod
    def _replace_action(action: CorporateAction, **changes: Any) -> CorporateAction:
        from dataclasses import replace

        return replace(action, **changes)

    @staticmethod
    def _default_key(operation: str, action: CorporateAction, context: AccountingContext) -> str:
        return f"m07:{operation.lower()}:{action.action_id}:r{action.revision}:{context.fund_id}:{context.account_id}"

    @staticmethod
    def _source_reference(
        operation: str, action: CorporateAction, context: AccountingContext, *, suffix: str
    ) -> str:
        return f"M07/{operation}/{action.action_id}/r{action.revision}/{context.fund_id}/{suffix}"

    def _maybe_fail(self, point: str) -> None:
        if self.failure_injector is not None:
            self.failure_injector(point)

    @staticmethod
    def _check(check_id: str, passed: bool, description: str) -> dict[str, Any]:
        return {
            "check_id": check_id,
            "status": "PASS" if passed else "FAIL",
            "description": description,
        }


def _action_from_payload(payload: dict[str, Any]) -> CorporateAction:
    def money(value: Any) -> Money | None:
        return None if value is None else Money.from_dict(value)

    def time(value: Any) -> datetime | None:
        return None if value is None else _parse_timestamp(str(value))

    provenance_payload = payload["provenance"]
    return CorporateAction(
        action_id=str(payload["action_id"]),
        revision=int(payload["revision"]),
        instrument_id=str(payload["instrument_id"]),
        listing_id=payload.get("listing_id"),
        instrument_class=str(payload["instrument_class"]),
        action_type=CorporateActionType(str(payload["action_type"])),
        status=CorporateActionStatus(
            str(payload.get("status", CorporateActionStatus.ANNOUNCED.value))
        ),
        announcement_at=_parse_timestamp(str(payload["announcement_at"])),
        ex_date=time(payload.get("ex_date")),
        record_date=time(payload.get("record_date")),
        payment_date=time(payload.get("payment_date")),
        effective_at=time(payload.get("effective_at")),
        known_at=_parse_timestamp(str(payload["known_at"])),
        system_available_at=_parse_timestamp(str(payload["system_available_at"])),
        processed_at=time(payload.get("processed_at")),
        recorded_at=_parse_timestamp(str(payload["recorded_at"])),
        income_kind=(
            None if payload.get("income_kind") is None else IncomeKind(str(payload["income_kind"]))
        ),
        gross_amount_per_unit=money(payload.get("gross_amount_per_unit")),
        withholding_mode=WithholdingMode(str(payload.get("withholding_mode", "UNKNOWN"))),
        withholding_amount_per_unit=money(payload.get("withholding_amount_per_unit")),
        withholding_rate=(
            None
            if payload.get("withholding_rate") is None
            else Decimal(str(payload["withholding_rate"]))
        ),
        fraction_policy=FractionPolicy(
            str(payload.get("fraction_policy", FractionPolicy.NOT_APPLICABLE.value))
        ),
        cash_in_lieu_price=money(payload.get("cash_in_lieu_price")),
        ratio_numerator=(
            None
            if payload.get("ratio_numerator") is None
            else Decimal(str(payload["ratio_numerator"]))
        ),
        ratio_denominator=(
            None
            if payload.get("ratio_denominator") is None
            else Decimal(str(payload["ratio_denominator"]))
        ),
        new_instrument_id=payload.get("new_instrument_id"),
        new_listing_id=payload.get("new_listing_id"),
        provenance=ActionProvenance(
            source=str(provenance_payload["source"]),
            source_reference=str(provenance_payload["source_reference"]),
            observed_at=_parse_timestamp(str(provenance_payload["observed_at"])),
            published_at=(
                None
                if provenance_payload.get("published_at") is None
                else _parse_timestamp(str(provenance_payload["published_at"]))
            ),
            provider_revision=provenance_payload.get("provider_revision"),
            payload_hash=provenance_payload.get("payload_hash"),
        ),
    )


def _decimal(value: Any, field_name: str) -> Decimal:
    return ensure_decimal(str(value), field_name=field_name)


def _parse_timestamp(value: str) -> datetime:
    return ensure_aware_utc(datetime.fromisoformat(value.replace("Z", "+00:00")))


def _timestamp(value: datetime) -> str:
    return ensure_aware_utc(value).isoformat().replace("+00:00", "Z")


def _optional_timestamp(value: datetime | None) -> str | None:
    return None if value is None else _timestamp(value)


def _hash(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
