"""Create the append-only M07 corporate-action and entitlement schema.

Revision ID: 0005_corporate_actions
Revises: 0004_valuation
Create Date: 2026-12-20
"""

from collections.abc import Sequence

from alembic import op

from hermes_capital.infrastructure.database.corporate_action_models import (
    CorporateActionEntitlementModel,
    CorporateActionPaymentModel,
    CorporateActionProcessingModel,
    CorporateActionRevisionModel,
)

revision: str = "0005_corporate_actions"
down_revision: str | None = "0004_valuation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
    CorporateActionRevisionModel.__table__,
    CorporateActionProcessingModel.__table__,
    CorporateActionEntitlementModel.__table__,
    CorporateActionPaymentModel.__table__,
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in _TABLES:
        table.create(bind=bind, checkfirst=False)


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(_TABLES):
        table.drop(bind=bind, checkfirst=False)
