"""Capability discovery with implementation and authorization separated."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request

from hermes_capital.api.dependencies import permission_dependency, request_id
from hermes_capital.api.security.models import Principal
from hermes_capital.api.serialization import envelope

router = APIRouter(tags=["capabilities"])

_CAPABILITIES: tuple[dict[str, Any], ...] = (
    {
        "id": "system.read",
        "implementation_status": "SUPPORTED_AND_VERIFIED",
        "permission": "system.read",
        "simulation_only": True,
        "limitations": ("LOCAL_ONLY",),
    },
    {
        "id": "portfolio.read",
        "implementation_status": "SUPPORTED_WITH_LIMITATIONS",
        "permission": "portfolio.read",
        "simulation_only": True,
        "limitations": ("PERSISTED_VALUATIONS_ONLY", "PAPER_ONLY"),
    },
    {
        "id": "valuations.read",
        "implementation_status": "SUPPORTED_WITH_LIMITATIONS",
        "permission": "valuations.read",
        "simulation_only": True,
        "limitations": ("IMMUTABLE_SNAPSHOTS", "NO_IMPLICIT_MARKET_REFRESH"),
    },
    {
        "id": "valuations.compute",
        "implementation_status": "SUPPORTED_WITH_LIMITATIONS",
        "permission": "valuations.compute",
        "simulation_only": True,
        "limitations": ("TRUSTED_APPLICATION_INPUTS_ONLY",),
    },
    {
        "id": "orders.preview",
        "implementation_status": "SUPPORTED_WITH_LIMITATIONS",
        "permission": "orders.preview",
        "simulation_only": True,
        "limitations": ("PAPER_ONLY", "NO_RESERVATION", "SUPPORTED_LISTINGS_ONLY"),
    },
    {
        "id": "orders.submit",
        "implementation_status": "SUPPORTED_WITH_LIMITATIONS",
        "permission": "orders.submit",
        "simulation_only": True,
        "limitations": ("PAPER_ONLY", "AUTHORIZED_LISTINGS_ONLY", "NO_REAL_BROKER"),
    },
    {
        "id": "orders.cancel",
        "implementation_status": "SUPPORTED_WITH_LIMITATIONS",
        "permission": "orders.cancel",
        "simulation_only": True,
        "limitations": ("PAPER_ONLY",),
    },
    {
        "id": "market.read",
        "implementation_status": "SUPPORTED_WITH_LIMITATIONS",
        "permission": "market.read",
        "simulation_only": True,
        "limitations": ("OFFLINE_BY_DEFAULT", "LIVE_NOT_VERIFIED"),
    },
    {
        "id": "corporate_actions.read",
        "implementation_status": "SUPPORTED_WITH_LIMITATIONS",
        "permission": "corporate_actions.read",
        "simulation_only": True,
        "limitations": ("SYNTHETIC_OFFLINE", "REVIEW_REQUIRED_FOR_COMPLEX_ACTIONS"),
    },
    {
        "id": "official_experiment",
        "implementation_status": "DISABLED",
        "permission": None,
        "simulation_only": True,
        "limitations": ("NOT_STARTED",),
    },
    {
        "id": "real_trading",
        "implementation_status": "DISABLED",
        "permission": None,
        "simulation_only": True,
        "limitations": ("DISABLED",),
    },
)


@router.get("/system/capabilities")
def capabilities(
    request: Request,
    principal: Principal = Depends(permission_dependency("capabilities.read")),
) -> dict[str, object]:
    container = request.app.state.container
    runtime_enabled = {
        "valuations.compute": container.financial.valuation_compute is not None,
        "orders.preview": bool(container.financial.listings),
        "orders.submit": bool(container.financial.listings),
        "orders.cancel": bool(container.financial.listings),
        "market.read": container.financial.market_ready,
        "corporate_actions.read": container.financial.ready,
    }
    output: list[dict[str, object]] = []
    for item in _CAPABILITIES:
        permission = item["permission"]
        capability_id = str(item["id"])
        enabled = item["implementation_status"] not in {"DISABLED", "DEFERRED"}
        enabled = runtime_enabled.get(capability_id, enabled)
        limitations = list(item["limitations"])
        if not enabled and item["implementation_status"] not in {"DISABLED", "DEFERRED"}:
            limitations.append("RUNTIME_DEPENDENCY_NOT_READY")
        output.append(
            {
                **item,
                "limitations": limitations,
                "enabled": enabled,
                "authorized": permission is not None and principal.has_permission(str(permission)),
            }
        )
    return envelope(
        output,
        request_id=request_id(request),
        environment=container.settings.environment.value,
    )
