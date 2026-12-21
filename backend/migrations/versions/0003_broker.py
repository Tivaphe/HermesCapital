"""Create the M04 paper-broker order and execution schema.

Revision ID: 0003_broker
Revises: 0002_accounting
Create Date: 2026-12-20
"""

from collections.abc import Sequence

from alembic import op

from hermes_capital.infrastructure.database.broker_models import (
    BrokerExecutionModel,
    BrokerIdempotencyModel,
    ExecutionEvidenceModel,
    MarketObservationModel,
    OrderEventModel,
    OrderModel,
)

revision: str = "0003_broker"
down_revision: str | None = "0002_accounting"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
    OrderModel.__table__,
    OrderEventModel.__table__,
    BrokerExecutionModel.__table__,
    ExecutionEvidenceModel.__table__,
    BrokerIdempotencyModel.__table__,
    MarketObservationModel.__table__,
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in _TABLES:
        table.create(bind=bind, checkfirst=False)


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(_TABLES):
        table.drop(bind=bind, checkfirst=False)
