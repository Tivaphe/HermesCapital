"""SQLAlchemy models for immutable M05 valuation evidence."""

from __future__ import annotations

from sqlalchemy import ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from hermes_capital.infrastructure.database.models import Base


class ValuationSnapshotModel(Base):
    """One persisted M05 result; the JSON payload is an audit snapshot."""

    __tablename__ = "valuation_snapshots"

    snapshot_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(200), nullable=False)
    experiment_id: Mapped[str] = mapped_column(String(120), nullable=False)
    fund_id: Mapped[str] = mapped_column(
        ForeignKey("funds.fund_id", ondelete="RESTRICT"), nullable=False
    )
    valuation_as_of: Mapped[str] = mapped_column(String(40), nullable=False)
    knowledge_cutoff: Mapped[str] = mapped_column(String(40), nullable=False)
    generated_at: Mapped[str] = mapped_column(String(40), nullable=False)
    accounting_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    base_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    policy_id: Mapped[str] = mapped_column(String(120), nullable=False)
    policy_version: Mapped[int] = mapped_column(Integer, nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    completeness: Mapped[str] = mapped_column(String(40), nullable=False)
    nav_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    gross_assets_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
    __table_args__ = (
        UniqueConstraint("fund_id", "request_id", name="uq_valuation_snapshots_fund_request"),
        Index("ix_valuation_snapshots_fund_revision", "fund_id", "accounting_revision"),
    )


class ValuationEvidenceModel(Base):
    """Minimal immutable reference to a price or FX fact used by a snapshot."""

    __tablename__ = "valuation_evidence"

    evidence_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("valuation_snapshots.snapshot_id", ondelete="RESTRICT"), nullable=False
    )
    evidence_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    reference: Mapped[str] = mapped_column(String(200), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    __table_args__ = (
        UniqueConstraint(
            "snapshot_id",
            "evidence_kind",
            "reference",
            name="uq_valuation_evidence_snapshot_kind_reference",
        ),
        Index("ix_valuation_evidence_snapshot", "snapshot_id"),
    )
