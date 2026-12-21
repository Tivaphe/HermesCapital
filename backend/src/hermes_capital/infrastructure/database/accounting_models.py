"""SQLAlchemy persistence models for the M03 accounting boundary.

Financial decimals are stored as validated canonical TEXT. The application
performs Decimal arithmetic before and after persistence; SQLite REAL is never
used for authoritative amounts or quantities.
"""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from hermes_capital.infrastructure.database.models import Base


class ExperimentModel(Base):
    __tablename__ = "experiments"

    experiment_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    protocol_version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)


class FundModel(Base):
    __tablename__ = "funds"

    fund_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(
        ForeignKey("experiments.experiment_id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    base_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    initial_capital_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
    __table_args__ = (
        CheckConstraint("mode = 'PAPER'", name="ck_funds_paper_mode"),
        CheckConstraint("initial_capital_text <> ''", name="ck_funds_initial_capital_text"),
        Index("ix_funds_experiment_id", "experiment_id"),
    )


class PortfolioAccountModel(Base):
    __tablename__ = "portfolio_accounts"

    account_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    account_type: Mapped[str] = mapped_column(String(32), nullable=False)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
    __table_args__ = (Index("ix_portfolio_accounts_fund_id", "fund_id"),)


class LedgerAccountModel(Base):
    __tablename__ = "ledger_accounts"

    ledger_account_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    account_class: Mapped[str] = mapped_column(String(32), nullable=False)
    normal_balance: Mapped[str] = mapped_column(String(16), nullable=False)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    parent_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    posting_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    __table_args__ = (
        UniqueConstraint("fund_id", "code", name="uq_ledger_accounts_fund_code"),
        Index("ix_ledger_accounts_fund_id", "fund_id"),
    )


class AccountingPolicyModel(Base):
    __tablename__ = "accounting_policies"

    policy_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    accounting_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    settlement_policy: Mapped[str] = mapped_column(String(64), nullable=False)
    cost_basis_method: Mapped[str] = mapped_column(String(64), nullable=False)
    allow_external_capital: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_margin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_short: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    __table_args__ = (
        UniqueConstraint("fund_id", "version", name="uq_accounting_policies_fund_version"),
    )


class AccountingEventModel(Base):
    __tablename__ = "accounting_events"

    event_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(
        ForeignKey("experiments.experiment_id", ondelete="RESTRICT"), nullable=False
    )
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_at: Mapped[str] = mapped_column(String(40), nullable=False)
    recorded_at: Mapped[str] = mapped_column(String(40), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    ledger_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    __table_args__ = (
        UniqueConstraint(
            "fund_id",
            "source_type",
            "source_reference",
            name="uq_accounting_events_source",
        ),
        Index("ix_accounting_events_fund_sequence", "fund_id", "ledger_sequence"),
    )


class JournalTransactionModel(Base):
    __tablename__ = "journal_transactions"

    transaction_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("accounting_events.event_id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    experiment_id: Mapped[str] = mapped_column(
        ForeignKey("experiments.experiment_id", ondelete="RESTRICT"), nullable=False
    )
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    transaction_type: Mapped[str] = mapped_column(String(64), nullable=False)
    accounting_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    effective_at: Mapped[str] = mapped_column(String(40), nullable=False)
    recorded_at: Mapped[str] = mapped_column(String(40), nullable=False)
    ledger_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(120), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    accounting_policy_version: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    reversal_reference: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)
    decision_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    order_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    execution_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    __table_args__ = (
        UniqueConstraint(
            "fund_id",
            "transaction_type",
            "source_reference",
            name="uq_journal_transactions_source",
        ),
        UniqueConstraint("fund_id", "ledger_sequence", name="uq_journal_transactions_sequence"),
        CheckConstraint("status IN ('STAGED', 'POSTED')", name="ck_journal_transactions_status"),
        Index("ix_journal_transactions_fund_sequence", "fund_id", "ledger_sequence"),
    )


class JournalLineModel(Base):
    __tablename__ = "journal_lines"

    line_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("journal_transactions.transaction_id", ondelete="RESTRICT"), nullable=False
    )
    ledger_account_id: Mapped[str] = mapped_column(
        ForeignKey("ledger_accounts.ledger_account_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str | None] = mapped_column(
        ForeignKey("portfolio_accounts.account_id", ondelete="RESTRICT"), nullable=True
    )
    side: Mapped[str] = mapped_column(String(16), nullable=False)
    accounting_amount_text: Mapped[str] = mapped_column(Text, nullable=False)
    native_amount_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    native_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    instrument_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    quantity_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    listing_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    fx_observation_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    accounting_classification: Mapped[str] = mapped_column(String(64), nullable=False)
    cost_basis_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    __table_args__ = (
        CheckConstraint("accounting_amount_text <> ''", name="ck_journal_lines_amount_text"),
        CheckConstraint("side IN ('DEBIT', 'CREDIT')", name="ck_journal_lines_side"),
        Index("ix_journal_lines_transaction_id", "transaction_id"),
    )


class LedgerRevisionModel(Base):
    __tablename__ = "ledger_revisions"

    revision_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    recorded_at: Mapped[str] = mapped_column(String(40), nullable=False)
    transaction_id: Mapped[str | None] = mapped_column(
        ForeignKey("journal_transactions.transaction_id", ondelete="RESTRICT"), nullable=True
    )
    event_id: Mapped[str | None] = mapped_column(
        ForeignKey("accounting_events.event_id", ondelete="RESTRICT"), nullable=True
    )
    __table_args__ = (
        UniqueConstraint("fund_id", "sequence", name="uq_ledger_revisions_fund_sequence"),
        CheckConstraint(
            "transaction_id IS NOT NULL OR event_id IS NOT NULL",
            name="ck_ledger_revisions_reference",
        ),
        Index("ix_ledger_revisions_fund_sequence", "fund_id", "sequence"),
    )


class IdempotencyRecordModel(Base):
    __tablename__ = "idempotency_records"

    idempotency_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result_type: Mapped[str] = mapped_column(String(64), nullable=False)
    result_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
    __table_args__ = (
        UniqueConstraint(
            "fund_id",
            "operation_type",
            "idempotency_key",
            name="uq_idempotency_scope_key",
        ),
    )


class QuantityMovementModel(Base):
    __tablename__ = "quantity_movements"

    movement_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("accounting_events.event_id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("journal_transactions.transaction_id", ondelete="RESTRICT"), nullable=False
    )
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        ForeignKey("portfolio_accounts.account_id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(String(120), nullable=False)
    listing_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    quantity_text: Mapped[str] = mapped_column(Text, nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    effective_at: Mapped[str] = mapped_column(String(40), nullable=False)
    ledger_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    source_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    __table_args__ = (
        CheckConstraint(
            "direction IN ('INCREASE', 'DECREASE')", name="ck_quantity_movements_direction"
        ),
        CheckConstraint("quantity_text <> ''", name="ck_quantity_movements_quantity_text"),
        Index("ix_quantity_movements_pool", "fund_id", "account_id", "instrument_id", "listing_id"),
    )


class CashReservationEventModel(Base):
    __tablename__ = "cash_reservation_events"

    event_id: Mapped[str] = mapped_column(
        ForeignKey("accounting_events.event_id", ondelete="RESTRICT"), primary_key=True
    )
    reservation_id: Mapped[str] = mapped_column(String(120), nullable=False)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        ForeignKey("portfolio_accounts.account_id", ondelete="RESTRICT"), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    amount_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
    effective_at: Mapped[str] = mapped_column(String(40), nullable=False)
    source_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    order_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    expiry_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    ledger_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    __table_args__ = (
        Index(
            "ix_cash_reservation_events_reservation", "fund_id", "reservation_id", "ledger_sequence"
        ),
    )


class PositionReservationEventModel(Base):
    __tablename__ = "position_reservation_events"

    event_id: Mapped[str] = mapped_column(
        ForeignKey("accounting_events.event_id", ondelete="RESTRICT"), primary_key=True
    )
    reservation_id: Mapped[str] = mapped_column(String(120), nullable=False)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        ForeignKey("portfolio_accounts.account_id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(String(120), nullable=False)
    listing_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
    effective_at: Mapped[str] = mapped_column(String(40), nullable=False)
    source_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    order_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    expiry_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    ledger_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    __table_args__ = (
        Index(
            "ix_position_reservation_events_reservation",
            "fund_id",
            "reservation_id",
            "ledger_sequence",
        ),
    )


class CostBasisMovementModel(Base):
    __tablename__ = "cost_basis_movements"

    movement_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("accounting_events.event_id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("journal_transactions.transaction_id", ondelete="RESTRICT"), nullable=False
    )
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        ForeignKey("portfolio_accounts.account_id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(String(120), nullable=False)
    listing_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    quantity_text: Mapped[str] = mapped_column(Text, nullable=False)
    cost_amount_text: Mapped[str] = mapped_column(Text, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    direction: Mapped[str] = mapped_column(String(32), nullable=False)
    pool_key: Mapped[str] = mapped_column(String(300), nullable=False)
    ledger_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    source_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    __table_args__ = (
        CheckConstraint(
            "direction IN ('ACQUISITION', 'DISPOSAL_ALLOCATION', 'REVERSAL')",
            name="ck_cost_basis_movements_direction",
        ),
        Index("ix_cost_basis_movements_pool", "fund_id", "pool_key", "ledger_sequence"),
    )


class CashCostMovementModel(Base):
    __tablename__ = "cash_cost_movements"

    movement_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("accounting_events.event_id", ondelete="RESTRICT"), nullable=False
    )
    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("journal_transactions.transaction_id", ondelete="RESTRICT"), nullable=False
    )
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        ForeignKey("portfolio_accounts.account_id", ondelete="RESTRICT"), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    native_amount_text: Mapped[str] = mapped_column(Text, nullable=False)
    accounting_amount_text: Mapped[str] = mapped_column(Text, nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    ledger_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    source_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    __table_args__ = (
        CheckConstraint(
            "direction IN ('INCREASE', 'DECREASE')", name="ck_cash_cost_movements_direction"
        ),
        Index(
            "ix_cash_cost_movements_pool", "fund_id", "account_id", "currency", "ledger_sequence"
        ),
    )
