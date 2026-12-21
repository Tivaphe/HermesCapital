"""Typed local API security identities and authorization facts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any


class PrincipalRole(StrEnum):
    """Roles available to the local API; none activates a real agent."""

    OWNER = "OWNER"
    OBSERVER = "OBSERVER"
    PORTFOLIO_MANAGER = "PORTFOLIO_MANAGER"
    RESEARCH_ANALYST = "RESEARCH_ANALYST"
    RISK_ANALYST = "RISK_ANALYST"
    INTERNAL_WORKER = "INTERNAL_WORKER"


class PrincipalType(StrEnum):
    """Origin of a local authenticated principal."""

    HUMAN = "HUMAN"
    MACHINE = "MACHINE"


class AuditResult(StrEnum):
    """Outcome recorded by the API audit boundary."""

    SUCCESS = "SUCCESS"
    DENIED = "DENIED"
    FAILURE = "FAILURE"
    REJECTED = "REJECTED"


ROLE_PERMISSIONS: dict[PrincipalRole, frozenset[str]] = {
    PrincipalRole.OWNER: frozenset(
        {
            "system.read",
            "capabilities.read",
            "funds.read",
            "accounts.read",
            "portfolio.read",
            "positions.read",
            "cash.read",
            "receivables.read",
            "allocations.read",
            "ledger.read",
            "transactions.read",
            "valuations.read",
            "valuations.compute",
            "orders.read",
            "orders.preview",
            "orders.submit",
            "orders.cancel",
            "executions.read",
            "market.read",
            "market.quality.read",
            "corporate_actions.read",
            "corporate_actions.review.read",
        }
    ),
    PrincipalRole.OBSERVER: frozenset(
        {
            "system.read",
            "capabilities.read",
            "funds.read",
            "accounts.read",
            "portfolio.read",
            "positions.read",
            "cash.read",
            "receivables.read",
            "allocations.read",
            "ledger.read",
            "transactions.read",
            "valuations.read",
            "executions.read",
            "market.read",
            "market.quality.read",
            "corporate_actions.read",
        }
    ),
    PrincipalRole.PORTFOLIO_MANAGER: frozenset(
        {
            "system.read",
            "capabilities.read",
            "funds.read",
            "accounts.read",
            "portfolio.read",
            "positions.read",
            "cash.read",
            "receivables.read",
            "allocations.read",
            "ledger.read",
            "transactions.read",
            "valuations.read",
            "valuations.compute",
            "orders.read",
            "orders.preview",
            "orders.submit",
            "orders.cancel",
            "executions.read",
            "market.read",
            "market.quality.read",
            "corporate_actions.read",
        }
    ),
    PrincipalRole.RESEARCH_ANALYST: frozenset(
        {
            "system.read",
            "capabilities.read",
            "market.read",
            "market.quality.read",
            "funds.read",
        }
    ),
    PrincipalRole.RISK_ANALYST: frozenset(
        {
            "system.read",
            "capabilities.read",
            "funds.read",
            "portfolio.read",
            "positions.read",
            "cash.read",
            "receivables.read",
            "allocations.read",
            "valuations.read",
            "market.read",
            "market.quality.read",
        }
    ),
    PrincipalRole.INTERNAL_WORKER: frozenset(
        {
            "system.read",
            "capabilities.read",
            "portfolio.read",
            "positions.read",
            "cash.read",
            "receivables.read",
            "valuations.read",
            "valuations.compute",
            "market.read",
        }
    ),
}


@dataclass(frozen=True, slots=True)
class Principal:
    """Authenticated principal with server-controlled permissions and scope."""

    principal_id: str
    name: str
    principal_type: PrincipalType
    roles: tuple[PrincipalRole, ...]
    permissions: frozenset[str]
    fund_ids: frozenset[str]
    account_ids: frozenset[str]
    environment: str
    enabled: bool
    expires_at: datetime | None
    created_at: datetime

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def can_access_fund(self, fund_id: str) -> bool:
        return fund_id in self.fund_ids

    def can_access_account(self, account_id: str) -> bool:
        return account_id in self.account_ids

    def public_dict(self) -> dict[str, Any]:
        return {
            "principal_id": self.principal_id,
            "name": self.name,
            "principal_type": self.principal_type.value,
            "roles": [role.value for role in self.roles],
            "permissions": sorted(self.permissions),
            "fund_ids": sorted(self.fund_ids),
            "account_ids": sorted(self.account_ids),
            "environment": self.environment,
            "enabled": self.enabled,
            "expires_at": None if self.expires_at is None else self.expires_at.isoformat(),
        }


@dataclass(frozen=True, slots=True)
class ProvisionedCredential:
    """One credential returned exactly once by explicit provisioning."""

    principal: Principal
    credential_id: str
    token: str
    token_prefix: str


@dataclass(frozen=True, slots=True)
class ApiIdempotencyRecord:
    """Durable replay record for a mutating HTTP operation."""

    payload_hash: str
    status_code: int
    response: dict[str, Any]
    resource_type: str | None
    resource_id: str | None


@dataclass(frozen=True, slots=True)
class AuthorizationDecision:
    """Safe, auditable authorization result."""

    allowed: bool
    code: str
    reason: str
