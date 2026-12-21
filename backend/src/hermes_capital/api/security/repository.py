"""Persistence adapter for local API principals, credentials and audit records."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from sqlalchemy import Connection, text


class ApiSecurityRepository:
    """Small SQL adapter bound to the existing capital database."""

    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    def one(
        self, statement: str, parameters: Mapping[str, Any] | None = None
    ) -> dict[str, Any] | None:
        row = self.connection.execute(text(statement), parameters or {}).mappings().first()
        return None if row is None else dict(row)

    def many(
        self, statement: str, parameters: Mapping[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        return [
            dict(row)
            for row in self.connection.execute(text(statement), parameters or {}).mappings()
        ]

    def insert_principal(self, values: Mapping[str, Any]) -> None:
        self.connection.execute(
            text(
                """
                INSERT INTO api_principals
                (principal_id, name, principal_type, roles_json, permissions_json,
                 fund_ids_json, account_ids_json, environment, enabled, expires_at,
                 created_at, updated_at, created_by)
                VALUES (:principal_id, :name, :principal_type, :roles_json, :permissions_json,
                        :fund_ids_json, :account_ids_json, :environment, :enabled, :expires_at,
                        :created_at, :updated_at, :created_by)
                """
            ),
            values,
        )

    def insert_credential(self, values: Mapping[str, Any]) -> None:
        self.connection.execute(
            text(
                """
                INSERT INTO api_credentials
                (credential_id, principal_id, token_hash, token_prefix, created_at,
                 expires_at, revoked_at, last_used_at)
                VALUES (:credential_id, :principal_id, :token_hash, :token_prefix, :created_at,
                        :expires_at, :revoked_at, :last_used_at)
                """
            ),
            values,
        )

    def principal(self, principal_id: str) -> dict[str, Any] | None:
        return self.one(
            "SELECT * FROM api_principals WHERE principal_id = :principal_id",
            {"principal_id": principal_id},
        )

    def principals(self) -> list[dict[str, Any]]:
        return self.many("SELECT * FROM api_principals ORDER BY created_at, principal_id")

    def credential_for_hash(self, token_hash: str) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT c.*, p.name, p.principal_type, p.roles_json, p.permissions_json,
                   p.fund_ids_json, p.account_ids_json, p.environment, p.enabled,
                   p.expires_at AS principal_expires_at, p.created_at AS principal_created_at
            FROM api_credentials c
            JOIN api_principals p ON p.principal_id = c.principal_id
            WHERE c.token_hash = :token_hash
            """,
            {"token_hash": token_hash},
        )

    def active_credentials(self, principal_id: str) -> list[dict[str, Any]]:
        return self.many(
            """
            SELECT credential_id, token_prefix, created_at, expires_at, revoked_at, last_used_at
            FROM api_credentials WHERE principal_id = :principal_id
            ORDER BY created_at DESC
            """,
            {"principal_id": principal_id},
        )

    def revoke_credentials(self, principal_id: str, revoked_at: str) -> None:
        self.connection.execute(
            text(
                """
                UPDATE api_credentials SET revoked_at = :revoked_at
                WHERE principal_id = :principal_id AND revoked_at IS NULL
                """
            ),
            {"principal_id": principal_id, "revoked_at": revoked_at},
        )

    def revoke_credential(self, credential_id: str, revoked_at: str) -> None:
        self.connection.execute(
            text(
                "UPDATE api_credentials SET revoked_at = :revoked_at "
                "WHERE credential_id = :credential_id"
            ),
            {"credential_id": credential_id, "revoked_at": revoked_at},
        )

    def disable_principal(self, principal_id: str, updated_at: str) -> None:
        self.connection.execute(
            text(
                "UPDATE api_principals SET enabled = 0, updated_at = :updated_at "
                "WHERE principal_id = :principal_id"
            ),
            {"principal_id": principal_id, "updated_at": updated_at},
        )

    def touch_credential(self, credential_id: str, last_used_at: str) -> None:
        self.connection.execute(
            text(
                "UPDATE api_credentials SET last_used_at = :last_used_at "
                "WHERE credential_id = :credential_id"
            ),
            {"credential_id": credential_id, "last_used_at": last_used_at},
        )

    def idempotency(
        self,
        principal_id: str,
        fund_id: str,
        operation: str,
        key: str,
    ) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM api_idempotency_records
            WHERE principal_id = :principal_id AND fund_id = :fund_id
              AND operation = :operation AND idempotency_key = :key
            """,
            {
                "principal_id": principal_id,
                "fund_id": fund_id,
                "operation": operation,
                "key": key,
            },
        )

    def insert_idempotency(self, values: Mapping[str, Any]) -> None:
        self.connection.execute(
            text(
                """
                INSERT OR IGNORE INTO api_idempotency_records
                (record_id, principal_id, fund_id, operation, idempotency_key, payload_hash,
                 status_code, response_json, resource_type, resource_id, created_at)
                VALUES (:record_id, :principal_id, :fund_id, :operation, :idempotency_key,
                        :payload_hash, :status_code, :response_json, :resource_type,
                        :resource_id, :created_at)
                """
            ),
            values,
        )

    def insert_audit(self, values: Mapping[str, Any]) -> None:
        self.connection.execute(
            text(
                """
                INSERT INTO api_audit_events
                (audit_event_id, request_id, occurred_at, principal_id, principal_type,
                 operation, fund_id, resource_type, resource_id, result, error_code,
                 duration_ms_text, financial_reference)
                VALUES (:audit_event_id, :request_id, :occurred_at, :principal_id,
                        :principal_type, :operation, :fund_id, :resource_type, :resource_id,
                        :result, :error_code, :duration_ms_text, :financial_reference)
                """
            ),
            values,
        )

    def audits(self, *, limit: int = 100) -> list[dict[str, Any]]:
        return self.many(
            "SELECT * FROM api_audit_events "
            "ORDER BY occurred_at DESC, audit_event_id DESC LIMIT :limit",
            {"limit": limit},
        )


def json_text(value: Any) -> str:
    """Serialize controlled security metadata deterministically."""

    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
