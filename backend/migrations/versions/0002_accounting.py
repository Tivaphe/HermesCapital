"""Create the exact-text M03 accounting ledger schema.

Revision ID: 0002_accounting
Revises: 0001_initial
Create Date: 2026-12-20
"""

from collections.abc import Sequence

from alembic import op

from hermes_capital.infrastructure.database.accounting_models import (
    AccountingEventModel,
    AccountingPolicyModel,
    CashCostMovementModel,
    CashReservationEventModel,
    CostBasisMovementModel,
    ExperimentModel,
    FundModel,
    IdempotencyRecordModel,
    JournalLineModel,
    JournalTransactionModel,
    LedgerAccountModel,
    LedgerRevisionModel,
    PortfolioAccountModel,
    PositionReservationEventModel,
    QuantityMovementModel,
)

revision: str = "0002_accounting"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
    ExperimentModel.__table__,
    FundModel.__table__,
    PortfolioAccountModel.__table__,
    LedgerAccountModel.__table__,
    AccountingPolicyModel.__table__,
    AccountingEventModel.__table__,
    JournalTransactionModel.__table__,
    JournalLineModel.__table__,
    LedgerRevisionModel.__table__,
    IdempotencyRecordModel.__table__,
    QuantityMovementModel.__table__,
    CashReservationEventModel.__table__,
    PositionReservationEventModel.__table__,
    CostBasisMovementModel.__table__,
    CashCostMovementModel.__table__,
)

_APPEND_ONLY_TABLES = (
    "accounting_events",
    "journal_lines",
    "ledger_revisions",
    "idempotency_records",
    "quantity_movements",
    "cash_reservation_events",
    "position_reservation_events",
    "cost_basis_movements",
    "cash_cost_movements",
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in _TABLES:
        table.create(bind=bind, checkfirst=False)

    op.execute(
        """
        CREATE TRIGGER prevent_posted_journal_transaction_update
        BEFORE UPDATE ON journal_transactions
        WHEN OLD.status = 'POSTED'
        BEGIN
            SELECT RAISE(ABORT, 'posted journal transactions are immutable');
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER prevent_posted_journal_transaction_delete
        BEFORE DELETE ON journal_transactions
        WHEN OLD.status = 'POSTED'
        BEGIN
            SELECT RAISE(ABORT, 'posted journal transactions cannot be deleted');
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER prevent_posted_journal_line_insert
        BEFORE INSERT ON journal_lines
        WHEN EXISTS (
            SELECT 1 FROM journal_transactions
            WHERE transaction_id = NEW.transaction_id AND status = 'POSTED'
        )
        BEGIN
            SELECT RAISE(ABORT, 'posted journal transactions cannot receive new lines');
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER prevent_journal_line_update
        BEFORE UPDATE ON journal_lines
        BEGIN
            SELECT RAISE(ABORT, 'journal lines are immutable');
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER prevent_journal_line_delete
        BEFORE DELETE ON journal_lines
        BEGIN
            SELECT RAISE(ABORT, 'journal lines cannot be deleted');
        END;
        """
    )
    for table in _APPEND_ONLY_TABLES:
        op.execute(
            f"""
            CREATE TRIGGER prevent_{table}_update
            BEFORE UPDATE ON {table}
            BEGIN
                SELECT RAISE(ABORT, '{table} are append-only');
            END;
            """
        )
        op.execute(
            f"""
            CREATE TRIGGER prevent_{table}_delete
            BEFORE DELETE ON {table}
            BEGIN
                SELECT RAISE(ABORT, '{table} are append-only');
            END;
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    for table in _APPEND_ONLY_TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS prevent_{table}_update")
        op.execute(f"DROP TRIGGER IF EXISTS prevent_{table}_delete")
    op.execute("DROP TRIGGER IF EXISTS prevent_journal_line_delete")
    op.execute("DROP TRIGGER IF EXISTS prevent_journal_line_update")
    op.execute("DROP TRIGGER IF EXISTS prevent_posted_journal_line_insert")
    op.execute("DROP TRIGGER IF EXISTS prevent_posted_journal_transaction_delete")
    op.execute("DROP TRIGGER IF EXISTS prevent_posted_journal_transaction_update")
    for table in reversed(_TABLES):
        table.drop(bind=bind, checkfirst=False)
