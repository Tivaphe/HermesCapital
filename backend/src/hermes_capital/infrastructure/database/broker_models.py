"""SQLAlchemy models for the offline, paper-only M04 broker.

Broker rows are operational projections and evidence. M03 remains the sole
source of financial balances, reservations and accounting transactions.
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


class OrderModel(Base):
    __tablename__ = "orders"

    order_id: Mapped[str] = mapped_column(String(140), primary_key=True)
    intent_id: Mapped[str] = mapped_column(String(140), nullable=False, unique=True)
    experiment_id: Mapped[str] = mapped_column(String(120), nullable=False)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        ForeignKey("portfolio_accounts.account_id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[str] = mapped_column(String(120), nullable=False)
    listing_id: Mapped[str] = mapped_column(String(120), nullable=False)
    instrument_class: Mapped[str] = mapped_column(String(32), nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    order_type: Mapped[str] = mapped_column(String(16), nullable=False)
    requested_quantity_text: Mapped[str] = mapped_column(Text, nullable=False)
    filled_quantity_text: Mapped[str] = mapped_column(Text, nullable=False)
    remaining_quantity_text: Mapped[str] = mapped_column(Text, nullable=False)
    limit_price_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    reservation_price_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    settlement_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    time_in_force: Mapped[str] = mapped_column(String(8), nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
    submitted_at: Mapped[str] = mapped_column(String(40), nullable=False)
    accepted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    expires_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    closed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    decision_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    mandate_version_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    broker_policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    execution_policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    fee_policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    reservation_id: Mapped[str | None] = mapped_column(String(140), nullable=True)
    reservation_amount_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    reservation_quantity_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejection_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(40), nullable=False)
    last_event_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    __table_args__ = (
        CheckConstraint("side IN ('BUY', 'SELL')", name="ck_orders_side"),
        CheckConstraint("order_type IN ('MARKET', 'LIMIT')", name="ck_orders_type"),
        CheckConstraint("status <> ''", name="ck_orders_status"),
        UniqueConstraint("fund_id", "idempotency_key", name="uq_orders_fund_idempotency"),
        Index("ix_orders_fund_status", "fund_id", "status"),
        Index("ix_orders_fund_instrument", "fund_id", "instrument_id", "listing_id"),
    )


class OrderEventModel(Base):
    __tablename__ = "order_events"

    event_id: Mapped[str] = mapped_column(String(140), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id", ondelete="RESTRICT"), nullable=False
    )
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    event_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    occurred_at: Mapped[str] = mapped_column(String(40), nullable=False)
    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(140), nullable=False)
    __table_args__ = (
        UniqueConstraint("order_id", "event_sequence", name="uq_order_events_sequence"),
        Index("ix_order_events_fund_order", "fund_id", "order_id", "event_sequence"),
    )


class BrokerExecutionModel(Base):
    __tablename__ = "broker_executions"

    execution_id: Mapped[str] = mapped_column(String(160), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id", ondelete="RESTRICT"), nullable=False
    )
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    fill_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    filled_quantity_text: Mapped[str] = mapped_column(Text, nullable=False)
    executed_unit_price_text: Mapped[str] = mapped_column(Text, nullable=False)
    gross_consideration_text: Mapped[str] = mapped_column(Text, nullable=False)
    commission_text: Mapped[str] = mapped_column(Text, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    observation_id: Mapped[str] = mapped_column(String(160), nullable=False)
    market_event_at: Mapped[str] = mapped_column(String(40), nullable=False)
    processed_at: Mapped[str] = mapped_column(String(40), nullable=False)
    accounting_transaction_id: Mapped[str] = mapped_column(String(140), nullable=False)
    reservation_movement_reference: Mapped[str | None] = mapped_column(String(140), nullable=True)
    execution_policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    fee_policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    __table_args__ = (
        UniqueConstraint("order_id", "fill_sequence", name="uq_broker_executions_order_sequence"),
        UniqueConstraint(
            "order_id", "observation_id", name="uq_broker_executions_order_observation"
        ),
        Index("ix_broker_executions_fund_order", "fund_id", "order_id"),
    )


class ExecutionEvidenceModel(Base):
    __tablename__ = "execution_evidence"

    evidence_id: Mapped[str] = mapped_column(String(160), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("broker_executions.execution_id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    source: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    observed_at: Mapped[str] = mapped_column(String(40), nullable=False)
    available_at: Mapped[str] = mapped_column(String(40), nullable=False)
    accepted_at: Mapped[str] = mapped_column(String(40), nullable=False)
    eligible_at: Mapped[str] = mapped_column(String(40), nullable=False)
    recorded_at: Mapped[str] = mapped_column(String(40), nullable=False)
    raw_bid_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_ask_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_reference_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    slippage_ratio_text: Mapped[str] = mapped_column(Text, nullable=False)
    spread_status: Mapped[str] = mapped_column(String(32), nullable=False)
    liquidity_assumption: Mapped[str] = mapped_column(String(64), nullable=False)
    data_quality: Mapped[str] = mapped_column(String(32), nullable=False)
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


class BrokerIdempotencyModel(Base):
    __tablename__ = "broker_idempotency_records"

    idempotency_id: Mapped[str] = mapped_column(String(160), primary_key=True)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    operation_type: Mapped[str] = mapped_column(String(48), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(220), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
    __table_args__ = (
        UniqueConstraint(
            "fund_id", "operation_type", "idempotency_key", name="uq_broker_idempotency"
        ),
    )


class MarketObservationModel(Base):
    __tablename__ = "market_observations"

    observation_id: Mapped[str] = mapped_column(String(160), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(String(120), nullable=False)
    listing_id: Mapped[str] = mapped_column(String(120), nullable=False)
    source: Mapped[str] = mapped_column(String(200), nullable=False)
    market_event_at: Mapped[str] = mapped_column(String(40), nullable=False)
    available_at: Mapped[str] = mapped_column(String(40), nullable=False)
    recorded_at: Mapped[str] = mapped_column(String(40), nullable=False)
    quote_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    market_state: Mapped[str] = mapped_column(String(24), nullable=False)
    bid_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ask_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    open_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    high_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    low_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    close_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    liquidity_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    consumed_liquidity_text: Mapped[str] = mapped_column(Text, nullable=False, default="0")
    data_quality: Mapped[str] = mapped_column(String(32), nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(40), nullable=False)
    provenance_json: Mapped[str] = mapped_column(Text, nullable=False)
    __table_args__ = (
        Index("ix_market_observations_listing_time", "listing_id", "market_event_at"),
    )
