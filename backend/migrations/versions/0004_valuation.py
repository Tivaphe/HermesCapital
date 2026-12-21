"""Create the M05 immutable valuation snapshot and evidence schema.

Revision ID: 0004_valuation
Revises: 0003_broker
Create Date: 2026-12-20
"""

from collections.abc import Sequence

from alembic import op

from hermes_capital.infrastructure.database.valuation_models import (
    ValuationEvidenceModel,
    ValuationSnapshotModel,
)

revision: str = "0004_valuation"
down_revision: str | None = "0003_broker"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (ValuationSnapshotModel.__table__, ValuationEvidenceModel.__table__)


def upgrade() -> None:
    bind = op.get_bind()
    for table in _TABLES:
        table.create(bind=bind, checkfirst=False)


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(_TABLES):
        table.drop(bind=bind, checkfirst=False)
