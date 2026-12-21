"""Read-only M07.1 corporate-action and entitlement endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from hermes_capital.api.dependencies import permission_dependency, request_id
from hermes_capital.api.security.models import Principal
from hermes_capital.api.serialization import envelope, safe_value

router = APIRouter(prefix="/funds/{fund_id}/corporate-actions", tags=["corporate-actions"])


def _env(request: Request) -> str:
    return str(request.app.state.container.settings.environment.value)


@router.get("")
def actions(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("corporate_actions.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.corporate_actions(principal, fund_id)
    return envelope(
        [safe_value(item) for item in data],
        request_id=request_id(request),
        environment=_env(request),
    )


@router.get("/reviews")
def reviews(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("corporate_actions.review.read")),
) -> dict[str, object]:
    actions_data = request.app.state.container.financial.corporate_actions(principal, fund_id)
    data = [
        item
        for item in actions_data
        if str(item.get("status")) in {"REVIEW_REQUIRED", "BLOCKED"}
        or str(item.get("support_level")) == "DETECTION_REVIEW"
    ]
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/reconciliation")
def reconciliation(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("corporate_actions.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.corporate_action_reconcile(principal, fund_id)
    return envelope(
        safe_value(data),
        request_id=request_id(request),
        environment=_env(request),
        quality=str(data.get("status")),
    )


@router.get("/entitlements")
def entitlements(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("corporate_actions.read")),
    account_id: str | None = None,
) -> dict[str, object]:
    data = request.app.state.container.financial.entitlements(principal, fund_id, account_id)
    return envelope(
        [safe_value(item) for item in data],
        request_id=request_id(request),
        environment=_env(request),
    )


@router.get("/{action_id}")
def action_detail(
    fund_id: str,
    action_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("corporate_actions.read")),
) -> dict[str, object]:
    actions_data = request.app.state.container.financial.corporate_actions(principal, fund_id)
    item = next((row for row in actions_data if str(row["action_id"]) == action_id), None)
    if item is None:
        from hermes_capital.api.errors import ResourceNotFound

        raise ResourceNotFound()
    item = {
        **item,
        "revisions": request.app.state.container.financial.corporate_action_revisions(
            principal, fund_id, action_id
        ),
    }
    return envelope(safe_value(item), request_id=request_id(request), environment=_env(request))


@router.get("/{action_id}/entitlements")
def action_entitlements(
    fund_id: str,
    action_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("corporate_actions.read")),
) -> dict[str, object]:
    actions_data = request.app.state.container.financial.corporate_actions(principal, fund_id)
    if not any(str(row["action_id"]) == action_id for row in actions_data):
        from hermes_capital.api.errors import ResourceNotFound

        raise ResourceNotFound()
    rows = request.app.state.container.financial.entitlements(principal, fund_id)
    data = [row for row in rows if str(row["action_id"]) == action_id]
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/{action_id}/payments")
def action_payments(
    fund_id: str,
    action_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("corporate_actions.read")),
) -> dict[str, object]:
    actions_data = request.app.state.container.financial.corporate_actions(principal, fund_id)
    if not any(str(row["action_id"]) == action_id for row in actions_data):
        from hermes_capital.api.errors import ResourceNotFound

        raise ResourceNotFound()
    data = request.app.state.container.financial.corporate_action_payments(
        principal, fund_id, action_id
    )
    return envelope(data, request_id=request_id(request), environment=_env(request))
