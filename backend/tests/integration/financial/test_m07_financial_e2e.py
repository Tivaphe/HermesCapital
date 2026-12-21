"""M07 financial proof: rights, income, FX, splits, review and recovery."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine

from hermes_capital.core.clock import FrozenClock
from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.corporate_actions import (
    ActionProvenance,
    CorporateAction,
    CorporateActionStatus,
    CorporateActionType,
    FractionPolicy,
    FxEvidence,
    IncomeKind,
    ProcessingStatus,
    WithholdingMode,
)
from hermes_capital.domain.money import Money
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.migrations import upgrade_database
from hermes_capital.services.accounting import (
    AccountingContext,
    AcquisitionCommand,
    InitialCapitalCommand,
    LedgerService,
)
from hermes_capital.services.corporate_actions import CorporateActionService

PROJECT_ROOT = Path(__file__).parents[4]
T0 = datetime(2026, 1, 2, 12, tzinfo=UTC)


def _context(number: int) -> AccountingContext:
    suffix = f"{number:04d}"
    return AccountingContext(
        experiment_id=ExperimentId(f"EXPERIMENT-M07-{suffix}"),
        fund_id=FundId(f"FUND-M07-{suffix}"),
        account_id=AccountId(f"ACCOUNT-M07-{suffix}"),
        experiment_name="M07 financial integration",
        fund_name=f"M07 fund {number}",
        account_name=f"M07 account {number}",
        initial_capital=Money(Decimal("10000"), "EUR"),
        protocol_version="0.7.0-dev",
    )


def _harness(
    tmp_path: Path, number: int
) -> tuple[LedgerService, AccountingContext, FrozenClock, Engine]:
    database = tmp_path / f"m07-{number}.sqlite3"
    upgrade_database(PROJECT_ROOT, database)
    engine = create_sqlite_engine(database)
    clock = FrozenClock(T0)
    context = _context(number)
    ledger = LedgerService(engine, clock)
    ledger.register_context(context, created_at=T0)
    ledger.post_initial_capital(
        InitialCapitalCommand(context, context.initial_capital, T0, f"m07-capital-{number}")
    )
    ledger.apply_acquisition(
        AcquisitionCommand(
            context,
            f"m07-acquisition-{number}",
            "INSTRUMENT-M07",
            "LISTING-M07",
            "EQUITY",
            Quantity(Decimal("10")),
            Money(Decimal("100"), "EUR"),
            Money(Decimal("1000"), "EUR"),
            Money.zero("EUR"),
            T0,
            f"m07-acquisition-key-{number}",
            f"m07-acquisition-source-{number}",
        )
    )
    return ledger, context, clock, engine


def _dividend(
    *,
    action_id: str,
    instrument_class: str = "EQUITY",
    currency: str = "EUR",
    income_kind: IncomeKind = IncomeKind.ORDINARY,
    withholding_mode: WithholdingMode = WithholdingMode.RATE,
    withholding_rate: Decimal | None = Decimal("0.10"),
    withholding_amount: Decimal | None = None,
    gross_amount: Decimal = Decimal("2"),
) -> CorporateAction:
    return CorporateAction(
        action_id=action_id,
        revision=1,
        instrument_id="INSTRUMENT-M07",
        listing_id="LISTING-M07",
        instrument_class=instrument_class,
        action_type=CorporateActionType.DIVIDEND,
        announcement_at=T0,
        ex_date=T0 + timedelta(days=2),
        record_date=T0 + timedelta(days=2),
        payment_date=T0 + timedelta(days=3),
        effective_at=T0 + timedelta(days=2),
        known_at=T0,
        system_available_at=T0,
        recorded_at=T0,
        provenance=ActionProvenance("fixture.m07", action_id, T0),
        income_kind=income_kind,
        gross_amount_per_unit=Money(gross_amount, currency),
        withholding_mode=withholding_mode,
        withholding_rate=withholding_rate,
        withholding_amount_per_unit=(
            None if withholding_amount is None else Money(withholding_amount, currency)
        ),
    )


def test_dividend_rights_accrual_payment_and_idempotence(tmp_path: Path) -> None:
    ledger, context, clock, engine = _harness(tmp_path, 1)
    service = CorporateActionService(ledger, clock)
    action = _dividend(action_id="M07-DIV-1")
    service.announce(action)
    announcement_replay = service.announce(action)
    assert announcement_replay.idempotent_replay is True

    clock.advance(timedelta(days=1))
    before_rights = service.process_income(action.action_id, context)
    assert before_rights.status is ProcessingStatus.BLOCKED
    assert ledger.replay(str(context.fund_id)).available_cash(
        str(context.account_id), "EUR"
    ).amount == Decimal("9000")

    clock.advance(timedelta(days=1))
    accrued = service.process_income(
        action.action_id, context, idempotency_key="m07-dividend-after-rights"
    )
    assert accrued.status is ProcessingStatus.COMPLETE
    assert accrued.details is not None
    assert accrued.details["gross"] == "20"
    assert accrued.details["withholding"] == "2.00"
    assert accrued.details["net"] == "18.00"
    replay = service.process_income(
        action.action_id, context, idempotency_key="m07-dividend-after-rights"
    )
    assert replay.idempotent_replay is True
    assert replay.entitlement_id == accrued.entitlement_id
    assert ledger.replay(str(context.fund_id)).available_cash(
        str(context.account_id), "EUR"
    ).amount == Decimal("9000")

    clock.advance(timedelta(days=1))
    assert accrued.entitlement_id is not None
    paid = service.pay_income(accrued.entitlement_id, context)
    assert paid.status is ProcessingStatus.COMPLETE
    paid_replay = service.pay_income(accrued.entitlement_id, context)
    assert paid_replay.idempotent_replay is True
    paid_with_another_key = service.pay_income(
        accrued.entitlement_id, context, idempotency_key="m07-payment-another-key"
    )
    assert paid_with_another_key.idempotent_replay is True
    assert paid_with_another_key.payment_id == paid.payment_id
    projection = ledger.replay(str(context.fund_id))
    assert projection.cash(str(context.account_id), "EUR").amount == Decimal("9018.00")
    assert projection.cost(
        str(context.account_id), "INSTRUMENT-M07", "LISTING-M07"
    ).amount == Decimal("1000")  # type: ignore[union-attr]
    assert service.reconcile(str(context.fund_id)).status == "PASS"
    engine.dispose()


def test_foreign_etf_distribution_requires_and_documents_fx(tmp_path: Path) -> None:
    ledger, context, clock, engine = _harness(tmp_path, 2)
    service = CorporateActionService(ledger, clock)
    action = _dividend(
        action_id="M07-ETF-USD",
        instrument_class="ETF",
        currency="USD",
        income_kind=IncomeKind.ETF_DISTRIBUTION,
        withholding_mode=WithholdingMode.PER_UNIT_AMOUNT,
        withholding_rate=None,
        withholding_amount=Decimal("0.25"),
        gross_amount=Decimal("1.25"),
    )
    service.announce(action)
    clock.advance(timedelta(days=2))
    missing_fx = service.process_income(action.action_id, context)
    assert missing_fx.status is ProcessingStatus.REVIEW_REQUIRED
    fx = FxEvidence("USD", "EUR", Decimal("0.9"), T0, T0, "fixture.fx", "USD-EUR-M07")
    accrued = service.process_income(
        action.action_id, context, fx=fx, idempotency_key="m07-etf-with-fx"
    )
    assert accrued.status is ProcessingStatus.COMPLETE
    assert accrued.details is not None
    assert accrued.details["accounting_net"] == "9.000"
    clock.advance(timedelta(days=1))
    assert accrued.entitlement_id is not None
    paid = service.pay_income(accrued.entitlement_id, context, fx=fx)
    assert paid.status is ProcessingStatus.COMPLETE
    assert paid.details is not None
    assert paid.details["fx_observation_reference"] == "USD-EUR-M07"
    assert ledger.replay(str(context.fund_id)).cash(
        str(context.account_id), "USD"
    ).amount == Decimal("10.00")
    assert service.reconcile(str(context.fund_id)).status == "PASS"
    engine.dispose()


def test_unknown_withholding_stays_in_review_without_posting_income(tmp_path: Path) -> None:
    ledger, context, clock, engine = _harness(tmp_path, 6)
    service = CorporateActionService(ledger, clock)
    action = _dividend(
        action_id="M07-WITHHOLDING-UNKNOWN",
        withholding_mode=WithholdingMode.UNKNOWN,
        withholding_rate=None,
    )
    service.announce(action)
    clock.advance(timedelta(days=2))
    result = service.process_income(action.action_id, context)
    assert result.status is ProcessingStatus.REVIEW_REQUIRED
    assert result.issues == ("Withholding treatment is not documented; no tax rule is inferred",)
    assert len(ledger.transactions(str(context.fund_id))) == 2
    assert service.reconcile(str(context.fund_id)).status == "PASS"
    engine.dispose()


def test_split_preserves_cost_and_cash_in_lieu_needs_explicit_price(tmp_path: Path) -> None:
    ledger, context, clock, engine = _harness(tmp_path, 3)
    service = CorporateActionService(ledger, clock)
    no_policy = CorporateAction(
        action_id="M07-SPLIT-REVIEW",
        revision=1,
        instrument_id="INSTRUMENT-M07",
        listing_id="LISTING-M07",
        instrument_class="EQUITY",
        action_type=CorporateActionType.REVERSE_SPLIT,
        announcement_at=T0,
        effective_at=T0 + timedelta(days=1),
        known_at=T0,
        system_available_at=T0,
        recorded_at=T0,
        provenance=ActionProvenance("fixture.m07", "split-review", T0),
        ratio_numerator=Decimal("1"),
        ratio_denominator=Decimal("3"),
    )
    service.announce(no_policy)
    clock.advance(timedelta(days=1))
    reviewed = service.process_split(no_policy.action_id, context)
    assert reviewed.status is ProcessingStatus.REVIEW_REQUIRED
    assert ledger.replay(str(context.fund_id)).quantity(
        str(context.account_id), "INSTRUMENT-M07", "LISTING-M07"
    ).value == Decimal("10")

    cil = CorporateAction(
        action_id="M07-SPLIT-CIL",
        revision=1,
        instrument_id="INSTRUMENT-M07",
        listing_id="LISTING-M07",
        instrument_class="EQUITY",
        action_type=CorporateActionType.REVERSE_SPLIT,
        announcement_at=clock.now(),
        effective_at=clock.now(),
        known_at=clock.now(),
        system_available_at=clock.now(),
        recorded_at=clock.now(),
        provenance=ActionProvenance("fixture.m07", "split-cil", clock.now()),
        ratio_numerator=Decimal("1"),
        ratio_denominator=Decimal("3"),
        fraction_policy=FractionPolicy.CASH_IN_LIEU,
        cash_in_lieu_price=Money(Decimal("120"), "EUR"),
    )
    service.announce(cil)
    result = service.process_split(cil.action_id, context)
    assert result.status is ProcessingStatus.COMPLETE
    split_replay = service.process_split(cil.action_id, context)
    assert split_replay.idempotent_replay is True
    assert split_replay.ledger_transaction_id == result.ledger_transaction_id
    assert result.details is not None
    assert result.details["quantity_after"] == "3"
    assert result.details["historical_cost_preserved"] is True
    projection = ledger.replay(str(context.fund_id))
    assert projection.quantity(
        str(context.account_id), "INSTRUMENT-M07", "LISTING-M07"
    ).value == Decimal("3.0000000000000000000000000000000000000000000000000")
    assert projection.cash(str(context.account_id), "EUR").amount > Decimal("9000")
    assert service.reconcile(str(context.fund_id)).status == "PASS"
    engine.dispose()


def test_processed_revision_requires_controlled_correction(tmp_path: Path) -> None:
    ledger, context, clock, engine = _harness(tmp_path, 8)
    service = CorporateActionService(ledger, clock)
    action = _dividend(action_id="M07-CORRECTION")
    service.announce(action)
    clock.advance(timedelta(days=2))
    original = service.process_income(action.action_id, context)
    assert original.status is ProcessingStatus.COMPLETE
    revised = replace(
        action,
        revision=2,
        status=CorporateActionStatus.REVISED,
        gross_amount_per_unit=Money(Decimal("3"), "EUR"),
        provenance=ActionProvenance("fixture.m07", "correction-r2", T0),
    )
    service.revise(revised)
    corrected = service.process_income(
        revised.action_id, context, idempotency_key="m07-correction-r2"
    )
    assert corrected.status is ProcessingStatus.REVIEW_REQUIRED
    assert corrected.issues == (
        "A prior action revision has an accrued entitlement; controlled correction is required",
    )
    assert len(service.entitlements(str(context.fund_id))) == 1
    assert len(ledger.transactions(str(context.fund_id))) == 3
    assert service.reconcile(str(context.fund_id)).status == "PASS"
    engine.dispose()


def test_cash_in_lieu_foreign_currency_requires_fx_before_mutating_quantity(tmp_path: Path) -> None:
    ledger, context, clock, engine = _harness(tmp_path, 7)
    service = CorporateActionService(ledger, clock)
    action = CorporateAction(
        action_id="M07-SPLIT-CIL-USD",
        revision=1,
        instrument_id="INSTRUMENT-M07",
        listing_id="LISTING-M07",
        instrument_class="EQUITY",
        action_type=CorporateActionType.REVERSE_SPLIT,
        announcement_at=T0,
        effective_at=T0,
        known_at=T0,
        system_available_at=T0,
        recorded_at=T0,
        provenance=ActionProvenance("fixture.m07", "split-cil-usd", T0),
        ratio_numerator=Decimal("1"),
        ratio_denominator=Decimal("3"),
        fraction_policy=FractionPolicy.CASH_IN_LIEU,
        cash_in_lieu_price=Money(Decimal("120"), "USD"),
    )
    service.announce(action)
    missing_fx = service.process_split(action.action_id, context)
    assert missing_fx.status is ProcessingStatus.REVIEW_REQUIRED
    assert ledger.replay(str(context.fund_id)).quantity(
        str(context.account_id), "INSTRUMENT-M07", "LISTING-M07"
    ).value == Decimal("10")
    fx = FxEvidence("USD", "EUR", Decimal("0.9"), T0, T0, "fixture.fx", "USD-CIL-M07")
    settled = service.process_split(
        action.action_id, context, fx=fx, idempotency_key="m07-split-cil-usd-fx"
    )
    assert settled.status is ProcessingStatus.COMPLETE
    projection = ledger.replay(str(context.fund_id))
    assert projection.quantity(
        str(context.account_id), "INSTRUMENT-M07", "LISTING-M07"
    ).value == Decimal("3.0000000000000000000000000000000000000000000000000")
    assert projection.cash(str(context.account_id), "USD").amount == Decimal(
        "39.999999999999999999999999999999999999999999999996"
    )
    assert service.reconcile(str(context.fund_id)).status == "PASS"
    engine.dispose()


def test_revisions_cancellations_complex_and_crypto_are_review_only(tmp_path: Path) -> None:
    ledger, context, clock, engine = _harness(tmp_path, 4)
    service = CorporateActionService(ledger, clock)
    action = _dividend(action_id="M07-REVISION")
    service.announce(action)
    revised = replace(
        action,
        revision=2,
        gross_amount_per_unit=Money(Decimal("3"), "EUR"),
        status=CorporateActionStatus.REVISED,
        provenance=ActionProvenance("fixture.m07", "revision-2", T0),
    )
    service.revise(revised)
    cancelled = service.cancel(action.action_id)
    assert cancelled.status == CorporateActionStatus.CANCELLED.value
    assert len(service.revisions(action.action_id)) == 3

    complex_action = CorporateAction(
        action_id="M07-MERGER",
        revision=1,
        instrument_id="INSTRUMENT-M07",
        listing_id="LISTING-M07",
        instrument_class="EQUITY",
        action_type=CorporateActionType.MERGER,
        announcement_at=clock.now(),
        effective_at=clock.now(),
        known_at=clock.now(),
        system_available_at=clock.now(),
        recorded_at=clock.now(),
        provenance=ActionProvenance("fixture.m07", "merger", clock.now()),
    )
    service.announce(complex_action)
    result = service.process_split(complex_action.action_id, context)
    assert result.status is ProcessingStatus.REVIEW_REQUIRED
    assert ledger.replay(str(context.fund_id)).quantity(
        str(context.account_id), "INSTRUMENT-M07", "LISTING-M07"
    ).value == Decimal("10")

    crypto_action = _dividend(
        action_id="M07-CRYPTO-INCOME",
        instrument_class="CRYPTO_ASSET",
        withholding_mode=WithholdingMode.NONE_DECLARED,
        withholding_rate=None,
    )
    service.announce(crypto_action)
    clock.advance(timedelta(days=2))
    crypto_result = service.process_income(crypto_action.action_id, context)
    assert crypto_result.status is ProcessingStatus.REVIEW_REQUIRED
    assert crypto_result.issues == ("Crypto income is detection/review only in M07",)
    engine.dispose()


def test_m07_atomic_recovery_rolls_back_m03_and_m07_together(tmp_path: Path) -> None:
    ledger, context, clock, engine = _harness(tmp_path, 5)
    state = {"fail": True}

    def fail_once(point: str) -> None:
        if point == "after_m03_income_accrual" and state["fail"]:
            state["fail"] = False
            raise RuntimeError(point)

    service = CorporateActionService(ledger, clock, failure_injector=fail_once)
    action = _dividend(action_id="M07-RECOVERY")
    service.announce(action)
    clock.advance(timedelta(days=2))
    with pytest.raises(RuntimeError):
        # The one-shot failure occurs after M03 staged its journal but before
        # M07 writes its entitlement; the shared transaction must roll back both.
        service.process_income(action.action_id, context, idempotency_key="m07-recovery-key")
    assert len(service.entitlements(str(context.fund_id))) == 0
    assert len(ledger.transactions(str(context.fund_id))) == 2
    service.failure_injector = None
    recovered = service.process_income(
        action.action_id, context, idempotency_key="m07-recovery-key"
    )
    assert recovered.status is ProcessingStatus.COMPLETE
    assert len(service.entitlements(str(context.fund_id))) == 1
    assert len(ledger.transactions(str(context.fund_id))) == 3
    assert service.reconcile(str(context.fund_id)).status == "PASS"
    engine.dispose()
