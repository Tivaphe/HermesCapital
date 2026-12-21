"""Local bearer-token provisioning, authentication, authorization and audit."""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from sqlalchemy import Engine

from hermes_capital.api.errors import (
    ApiError,
    AuthenticationRequired,
    PermissionDenied,
    ServiceNotReady,
)
from hermes_capital.api.security.models import (
    ROLE_PERMISSIONS,
    ApiIdempotencyRecord,
    AuditResult,
    Principal,
    PrincipalRole,
    PrincipalType,
    ProvisionedCredential,
)
from hermes_capital.api.security.repository import ApiSecurityRepository, json_text
from hermes_capital.core.clock import Clock, ensure_aware


def timestamp(value: datetime) -> str:
    """Serialize an aware timestamp as canonical UTC text."""

    return ensure_aware(value).isoformat().replace("+00:00", "Z")


def parse_timestamp(value: str | None) -> datetime | None:
    """Parse optional canonical timestamp text."""

    return (
        None
        if value is None
        else ensure_aware(datetime.fromisoformat(value.replace("Z", "+00:00")))
    )


class SecurityService:
    """Durable local API security boundary backed by the capital database."""

    def __init__(self, engine: Engine, clock: Clock) -> None:
        self.engine = engine
        self.clock = clock

    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    @staticmethod
    def _new_id(prefix: str) -> str:
        return f"{prefix}-{uuid4()}"

    @staticmethod
    def _principal_from_row(row: dict[str, Any]) -> Principal:
        roles = tuple(PrincipalRole(value) for value in json.loads(str(row["roles_json"])))
        return Principal(
            principal_id=str(row["principal_id"]),
            name=str(row["name"]),
            principal_type=PrincipalType(str(row["principal_type"])),
            roles=roles,
            permissions=frozenset(json.loads(str(row["permissions_json"]))),
            fund_ids=frozenset(json.loads(str(row["fund_ids_json"]))),
            account_ids=frozenset(json.loads(str(row["account_ids_json"]))),
            environment=str(row["environment"]),
            enabled=bool(row["enabled"]),
            expires_at=parse_timestamp(
                None if row.get("expires_at") is None else str(row["expires_at"])
            ),
            created_at=parse_timestamp(
                str(row.get("created_at") or row.get("principal_created_at"))
            )
            or datetime.min.replace(tzinfo=UTC),
        )

    def provision(
        self,
        *,
        name: str,
        role: PrincipalRole,
        environment: str,
        fund_ids: Iterable[str] = (),
        account_ids: Iterable[str] = (),
        principal_type: PrincipalType = PrincipalType.HUMAN,
        expires_at: datetime | None = None,
        created_by: str | None = None,
        extra_permissions: Iterable[str] = (),
    ) -> ProvisionedCredential:
        """Explicitly create a principal and return a random token once."""

        normalized_name = name.strip()
        if not normalized_name:
            raise ApiError(422, "INVALID_PRINCIPAL", "Invalid principal", "A name is required.")
        if expires_at is not None:
            expires_at = ensure_aware(expires_at)
            if expires_at <= ensure_aware(self.clock.now()):
                raise ApiError(
                    422, "INVALID_EXPIRATION", "Invalid expiration", "Expiration must be future."
                )
        role_permissions = set(ROLE_PERMISSIONS[role])
        extras = set(extra_permissions)
        unknown = extras - set().union(*[set(item) for item in ROLE_PERMISSIONS.values()])
        if unknown:
            raise ApiError(
                422, "INVALID_PERMISSION", "Invalid permission", "Unsupported permission."
            )
        permissions = role_permissions | extras
        principal_id = self._new_id("PRINCIPAL")
        credential_id = self._new_id("CREDENTIAL")
        token = f"hc_local_{secrets.token_urlsafe(32)}"
        now = ensure_aware(self.clock.now())
        principal = Principal(
            principal_id=principal_id,
            name=normalized_name,
            principal_type=principal_type,
            roles=(role,),
            permissions=frozenset(permissions),
            fund_ids=frozenset(item.strip() for item in fund_ids if item.strip()),
            account_ids=frozenset(item.strip() for item in account_ids if item.strip()),
            environment=environment,
            enabled=True,
            expires_at=expires_at,
            created_at=now,
        )
        with self.engine.begin() as connection:
            repository = ApiSecurityRepository(connection)
            repository.insert_principal(
                {
                    "principal_id": principal.principal_id,
                    "name": principal.name,
                    "principal_type": principal.principal_type.value,
                    "roles_json": json_text([item.value for item in principal.roles]),
                    "permissions_json": json_text(sorted(principal.permissions)),
                    "fund_ids_json": json_text(sorted(principal.fund_ids)),
                    "account_ids_json": json_text(sorted(principal.account_ids)),
                    "environment": principal.environment,
                    "enabled": True,
                    "expires_at": None if expires_at is None else timestamp(expires_at),
                    "created_at": timestamp(now),
                    "updated_at": timestamp(now),
                    "created_by": created_by,
                }
            )
            repository.insert_credential(
                {
                    "credential_id": credential_id,
                    "principal_id": principal.principal_id,
                    "token_hash": self._hash_token(token),
                    "token_prefix": token[:12],
                    "created_at": timestamp(now),
                    "expires_at": None if expires_at is None else timestamp(expires_at),
                    "revoked_at": None,
                    "last_used_at": None,
                }
            )
        return ProvisionedCredential(principal, credential_id, token, token[:12])

    def list_principals(self) -> list[dict[str, Any]]:
        with self.engine.connect() as connection:
            repository = ApiSecurityRepository(connection)
            output: list[dict[str, Any]] = []
            for row in repository.principals():
                principal = self._principal_from_row(row)
                output.append(
                    {
                        **principal.public_dict(),
                        "credentials": repository.active_credentials(principal.principal_id),
                    }
                )
            return output

    def revoke(self, principal_id: str) -> None:
        now = timestamp(self.clock.now())
        with self.engine.begin() as connection:
            repository = ApiSecurityRepository(connection)
            if repository.principal(principal_id) is None:
                raise ApiError(
                    404, "PRINCIPAL_NOT_FOUND", "Principal unavailable", "Principal not found."
                )
            repository.disable_principal(principal_id, now)
            repository.revoke_credentials(principal_id, now)

    def rotate(self, principal_id: str) -> ProvisionedCredential:
        with self.engine.begin() as connection:
            repository = ApiSecurityRepository(connection)
            row = repository.principal(principal_id)
            if row is None:
                raise ApiError(
                    404, "PRINCIPAL_NOT_FOUND", "Principal unavailable", "Principal not found."
                )
            if not bool(row["enabled"]):
                raise ApiError(
                    409, "PRINCIPAL_DISABLED", "Principal disabled", "Principal is disabled."
                )
            principal = self._principal_from_row(row)
            now = ensure_aware(self.clock.now())
            repository.revoke_credentials(principal_id, timestamp(now))
            token = f"hc_local_{secrets.token_urlsafe(32)}"
            credential_id = self._new_id("CREDENTIAL")
            repository.insert_credential(
                {
                    "credential_id": credential_id,
                    "principal_id": principal_id,
                    "token_hash": self._hash_token(token),
                    "token_prefix": token[:12],
                    "created_at": timestamp(now),
                    "expires_at": None
                    if principal.expires_at is None
                    else timestamp(principal.expires_at),
                    "revoked_at": None,
                    "last_used_at": None,
                }
            )
            return ProvisionedCredential(principal, credential_id, token, token[:12])

    def authenticate(self, token: str, environment: str) -> Principal:
        if not token or len(token) > 512:
            raise AuthenticationRequired()
        digest = self._hash_token(token)
        now = ensure_aware(self.clock.now())
        with self.engine.begin() as connection:
            repository = ApiSecurityRepository(connection)
            try:
                row = repository.credential_for_hash(digest)
            except Exception as exc:
                raise ServiceNotReady(
                    "The API security schema is unavailable; run the explicit database upgrade."
                ) from exc
            if row is None:
                raise AuthenticationRequired("The bearer credential is invalid.")
            principal = self._principal_from_row(row)
            revoked = row.get("revoked_at") is not None
            credential_expired = parse_timestamp(
                None if row.get("expires_at") is None else str(row["expires_at"])
            )
            if revoked or not principal.enabled:
                raise AuthenticationRequired("The bearer credential is revoked or disabled.")
            if principal.environment != environment:
                raise AuthenticationRequired(
                    "The bearer credential is not valid in this environment."
                )
            if principal.expires_at is not None and principal.expires_at <= now:
                raise AuthenticationRequired("The principal credential is expired.")
            if credential_expired is not None and credential_expired <= now:
                raise AuthenticationRequired("The bearer credential is expired.")
            repository.touch_credential(str(row["credential_id"]), timestamp(now))
            return principal

    @staticmethod
    def authorize(
        principal: Principal,
        permission: str,
        *,
        fund_id: str | None = None,
        account_id: str | None = None,
    ) -> None:
        if not principal.has_permission(permission):
            raise PermissionDenied()
        if fund_id is not None and not principal.can_access_fund(fund_id):
            raise PermissionDenied("The principal is not scoped to this fund.")
        if account_id is not None and not principal.can_access_account(account_id):
            raise PermissionDenied("The principal is not scoped to this account.")

    def get_idempotency(
        self, principal_id: str, fund_id: str, operation: str, key: str
    ) -> ApiIdempotencyRecord | None:
        with self.engine.connect() as connection:
            row = ApiSecurityRepository(connection).idempotency(
                principal_id, fund_id, operation, key
            )
        if row is None:
            return None
        return ApiIdempotencyRecord(
            payload_hash=str(row["payload_hash"]),
            status_code=int(row["status_code"]),
            response=json.loads(str(row["response_json"])),
            resource_type=None if row["resource_type"] is None else str(row["resource_type"]),
            resource_id=None if row["resource_id"] is None else str(row["resource_id"]),
        )

    def store_idempotency(
        self,
        *,
        principal_id: str,
        fund_id: str,
        operation: str,
        key: str,
        payload_hash: str,
        status_code: int,
        response: dict[str, Any],
        resource_type: str | None = None,
        resource_id: str | None = None,
    ) -> None:
        with self.engine.begin() as connection:
            repository = ApiSecurityRepository(connection)
            repository.insert_idempotency(
                {
                    "record_id": self._new_id("API-IDEMPOTENCY"),
                    "principal_id": principal_id,
                    "fund_id": fund_id,
                    "operation": operation,
                    "idempotency_key": key,
                    "payload_hash": payload_hash,
                    "status_code": status_code,
                    "response_json": json_text(response),
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                    "created_at": timestamp(self.clock.now()),
                }
            )
            existing = repository.idempotency(principal_id, fund_id, operation, key)
            if existing is not None and str(existing["payload_hash"]) != payload_hash:
                raise ApiError(
                    409,
                    "IDEMPOTENCY_CONFLICT",
                    "State conflict",
                    "The same key was used with a materially different payload.",
                )

    def audit(
        self,
        *,
        request_id: str,
        operation: str,
        result: AuditResult,
        duration_ms: Decimal,
        principal: Principal | None = None,
        fund_id: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        error_code: str | None = None,
        financial_reference: str | None = None,
    ) -> None:
        try:
            with self.engine.begin() as connection:
                ApiSecurityRepository(connection).insert_audit(
                    {
                        "audit_event_id": self._new_id("AUDIT"),
                        "request_id": request_id,
                        "occurred_at": timestamp(self.clock.now()),
                        "principal_id": None if principal is None else principal.principal_id,
                        "principal_type": None
                        if principal is None
                        else principal.principal_type.value,
                        "operation": operation,
                        "fund_id": fund_id,
                        "resource_type": resource_type,
                        "resource_id": resource_id,
                        "result": result.value,
                        "error_code": error_code,
                        "duration_ms_text": str(duration_ms),
                        "financial_reference": financial_reference,
                    }
                )
        except Exception:
            # Audit failure must never expose database details to the caller. The
            # route still returns the business result; health reports the store.
            return

    def audit_events(self, *, limit: int = 100) -> list[dict[str, Any]]:
        with self.engine.connect() as connection:
            return ApiSecurityRepository(connection).audits(limit=max(1, min(limit, 200)))
