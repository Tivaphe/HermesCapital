"""Create durable local API security, idempotency and audit tables.

Revision ID: 0006_api_security
Revises: 0005_corporate_actions
Create Date: 2026-12-20
"""

from collections.abc import Sequence

from alembic import op
from sqlalchemy import (
    Boolean,
    Column,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
)

revision: str = "0006_api_security"
down_revision: str | None = "0005_corporate_actions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_METADATA = MetaData()


api_principals = Table(
    "api_principals",
    _METADATA,
    Column("principal_id", String(140), primary_key=True),
    Column("name", String(200), nullable=False),
    Column("principal_type", String(48), nullable=False),
    Column("roles_json", Text, nullable=False),
    Column("permissions_json", Text, nullable=False),
    Column("fund_ids_json", Text, nullable=False),
    Column("account_ids_json", Text, nullable=False),
    Column("environment", String(32), nullable=False),
    Column("enabled", Boolean, nullable=False, server_default="1"),
    Column("expires_at", String(40), nullable=True),
    Column("created_at", String(40), nullable=False),
    Column("updated_at", String(40), nullable=False),
    Column("created_by", String(140), nullable=True),
)

api_credentials = Table(
    "api_credentials",
    _METADATA,
    Column("credential_id", String(160), primary_key=True),
    Column(
        "principal_id",
        String(140),
        ForeignKey("api_principals.principal_id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("token_hash", String(64), nullable=False, unique=True),
    Column("token_prefix", String(16), nullable=False),
    Column("created_at", String(40), nullable=False),
    Column("expires_at", String(40), nullable=True),
    Column("revoked_at", String(40), nullable=True),
    Column("last_used_at", String(40), nullable=True),
)

api_idempotency_records = Table(
    "api_idempotency_records",
    _METADATA,
    Column("record_id", String(160), primary_key=True),
    Column("principal_id", String(140), nullable=False),
    Column("fund_id", String(140), nullable=False),
    Column("operation", String(80), nullable=False),
    Column("idempotency_key", String(220), nullable=False),
    Column("payload_hash", String(64), nullable=False),
    Column("status_code", Integer, nullable=False),
    Column("response_json", Text, nullable=False),
    Column("resource_type", String(64), nullable=True),
    Column("resource_id", String(160), nullable=True),
    Column("created_at", String(40), nullable=False),
    UniqueConstraint(
        "principal_id",
        "fund_id",
        "operation",
        "idempotency_key",
        name="uq_api_idempotency_scope_key",
    ),
)

api_audit_events = Table(
    "api_audit_events",
    _METADATA,
    Column("audit_event_id", String(160), primary_key=True),
    Column("request_id", String(140), nullable=False),
    Column("occurred_at", String(40), nullable=False),
    Column("principal_id", String(140), nullable=True),
    Column("principal_type", String(48), nullable=True),
    Column("operation", String(120), nullable=False),
    Column("fund_id", String(140), nullable=True),
    Column("resource_type", String(64), nullable=True),
    Column("resource_id", String(160), nullable=True),
    Column("result", String(32), nullable=False),
    Column("error_code", String(96), nullable=True),
    Column("duration_ms_text", Text, nullable=False),
    Column("financial_reference", String(200), nullable=True),
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in (api_principals, api_credentials, api_idempotency_records, api_audit_events):
        table.create(bind=bind, checkfirst=False)


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(
        (api_audit_events, api_idempotency_records, api_credentials, api_principals)
    ):
        table.drop(bind=bind, checkfirst=False)
