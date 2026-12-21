"""SQLAlchemy models for the append-only M07 corporate-action boundary."""

# ruff: noqa: E501

from __future__ import annotations

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from hermes_capital.infrastructure.database.models import Base


class CorporateActionRevisionModel(Base):
    """One immutable announcement, revision or cancellation payload."""

    __tablename__ = "corporate_action_revisions"

    action_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    instrument_id: Mapped[str] = mapped_column(String(200), nullable=False)
    listing_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    instrument_class: Mapped[str] = mapped_column(String(64), nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    support_level: Mapped[str] = mapped_column(String(40), nullable=False)
    announcement_at: Mapped[str] = mapped_column(String(40), nullable=False)
    ex_date: Mapped[str | None] = mapped_column(String(40), nullable=True)
    record_date: Mapped[str | None] = mapped_column(String(40), nullable=True)
    payment_date: Mapped[str | None] = mapped_column(String(40), nullable=True)
    effective_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    known_at: Mapped[str] = mapped_column(String(40), nullable=False)
    system_available_at: Mapped[str] = mapped_column(String(40), nullable=False)
    processed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    recorded_at: Mapped[str] = mapped_column(String(40), nullable=False)
    income_kind: Mapped[str | None] = mapped_column(String(40), nullable=True)
    gross_amount_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    gross_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    withholding_mode: Mapped[str] = mapped_column(String(40), nullable=False)
    withholding_amount_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    withholding_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    withholding_rate_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    fraction_policy: Mapped[str] = mapped_column(String(40), nullable=False)
    cash_in_lieu_price_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    cash_in_lieu_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    ratio_numerator_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ratio_denominator_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_instrument_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    new_listing_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source: Mapped[str] = mapped_column(String(200), nullable=False)
    source_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    provenance_observed_at: Mapped[str] = mapped_column(String(40), nullable=False)
    provenance_published_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    provider_revision: Mapped[str | None] = mapped_column(String(120), nullable=True)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    __table_args__ = (
        CheckConstraint("revision >= 1", name="ck_corporate_action_revision_positive"),
        UniqueConstraint("action_id", "revision", name="uq_corporate_action_revision"),
        Index("ix_corporate_action_instrument_effective", "instrument_id", "effective_at"),
        Index("ix_corporate_action_status", "status"),
    )


class CorporateActionProcessingModel(Base):
    """Append-only processing outcome and idempotency evidence."""

    __tablename__ = "corporate_action_processing"

    processing_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    action_id: Mapped[str] = mapped_column(String(200), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        ForeignKey("portfolio_accounts.account_id", ondelete="RESTRICT"), nullable=False
    )
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(240), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    ledger_transaction_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[str] = mapped_column(String(40), nullable=False)
    recorded_at: Mapped[str] = mapped_column(String(40), nullable=False)
    __table_args__ = (
        UniqueConstraint(
            "fund_id",
            "account_id",
            "action_id",
            "revision",
            "operation_type",
            "idempotency_key",
            name="uq_corporate_action_processing_idempotency",
        ),
        Index("ix_corporate_action_processing_action", "action_id", "revision"),
        Index("ix_corporate_action_processing_fund", "fund_id", "account_id"),
    )


class CorporateActionEntitlementModel(Base):
    """One historical right, uniquely accrued for an account and revision."""

    __tablename__ = "corporate_action_entitlements"

    entitlement_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    action_id: Mapped[str] = mapped_column(String(200), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        ForeignKey("portfolio_accounts.account_id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(String(200), nullable=False)
    listing_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    rights_as_of: Mapped[str] = mapped_column(String(40), nullable=False)
    holding_quantity_text: Mapped[str] = mapped_column(Text, nullable=False)
    gross_amount_text: Mapped[str] = mapped_column(Text, nullable=False)
    withholding_amount_text: Mapped[str] = mapped_column(Text, nullable=False)
    net_amount_text: Mapped[str] = mapped_column(Text, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    accounting_gross_text: Mapped[str] = mapped_column(Text, nullable=False)
    accounting_withholding_text: Mapped[str] = mapped_column(Text, nullable=False)
    accounting_net_text: Mapped[str] = mapped_column(Text, nullable=False)
    fx_observation_reference: Mapped[str | None] = mapped_column(String(240), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    accrual_transaction_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    recorded_at: Mapped[str] = mapped_column(String(40), nullable=False)
    __table_args__ = (
        UniqueConstraint(
            "fund_id",
            "account_id",
            "action_id",
            "revision",
            name="uq_corporate_action_entitlement_account_revision",
        ),
        Index("ix_corporate_action_entitlement_fund", "fund_id", "account_id"),
    )


class CorporateActionPaymentModel(Base):
    """One append-only settlement of an entitlement."""

    __tablename__ = "corporate_action_payments"

    payment_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    entitlement_id: Mapped[str] = mapped_column(
        ForeignKey("corporate_action_entitlements.entitlement_id", ondelete="RESTRICT"),
        nullable=False,
    )
    action_id: Mapped[str] = mapped_column(String(200), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        ForeignKey("portfolio_accounts.account_id", ondelete="RESTRICT"), nullable=False
    )
    settlement_amount_text: Mapped[str] = mapped_column(Text, nullable=False)
    accounting_amount_text: Mapped[str] = mapped_column(Text, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    fx_observation_reference: Mapped[str | None] = mapped_column(String(240), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    ledger_transaction_id: Mapped[str] = mapped_column(String(200), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(240), nullable=False)
    paid_at: Mapped[str] = mapped_column(String(40), nullable=False)
    recorded_at: Mapped[str] = mapped_column(String(40), nullable=False)
    __table_args__ = (
        UniqueConstraint(
            "entitlement_id", "idempotency_key", name="uq_corporate_action_payment_idempotency"
        ),
        Index("ix_corporate_action_payment_entitlement", "entitlement_id"),
    )
