"""Authenticated PAPER order reads, preview, submit and cancel."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Header, Query, Request

from hermes_capital.api.dependencies import permission_dependency, request_id
from hermes_capital.api.idempotency import payload_hash, replay_or_none, require_key
from hermes_capital.api.schemas.orders import CancellationRequest, OrderPreviewRequest, OrderRequest
from hermes_capital.api.security.models import Principal
from hermes_capital.api.serialization import envelope, safe_value

router = APIRouter(prefix="/funds/{fund_id}", tags=["orders", "executions"])


def _env(request: Request) -> str:
    return str(request.app.state.container.settings.environment.value)


@router.get("/orders")
def list_orders(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("orders.read")),
    status: str | None = Query(None, max_length=32),
) -> dict[str, object]:
    rows = request.app.state.container.financial.orders(principal, fund_id, status=status)
    return envelope(
        [safe_value(row) for row in rows], request_id=request_id(request), environment=_env(request)
    )


@router.get("/orders/{order_id}")
def get_order(
    fund_id: str,
    order_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("orders.read")),
) -> dict[str, object]:
    row = request.app.state.container.financial.order(principal, fund_id, order_id)
    return envelope(safe_value(row), request_id=request_id(request), environment=_env(request))


@router.get("/orders/{order_id}/events")
def order_events(
    fund_id: str,
    order_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("orders.read")),
) -> dict[str, object]:
    rows = request.app.state.container.financial.order_events(principal, fund_id, order_id)
    return envelope(
        [safe_value(row) for row in rows], request_id=request_id(request), environment=_env(request)
    )


@router.get("/executions")
def executions(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("executions.read")),
    order_id: str | None = Query(None, max_length=160),
) -> dict[str, object]:
    rows = request.app.state.container.financial.executions(principal, fund_id, order_id=order_id)
    return envelope(
        [safe_value(row) for row in rows], request_id=request_id(request), environment=_env(request)
    )


@router.post("/orders/preview")
def preview(
    fund_id: str,
    body: OrderPreviewRequest,
    request: Request,
    principal: Principal = Depends(permission_dependency("orders.preview")),
) -> dict[str, object]:
    data = request.app.state.container.financial.preview_order(principal, fund_id, body)
    return envelope(
        safe_value(data),
        request_id=request_id(request),
        environment=_env(request),
        quality=str(data.get("status")),
    )


@router.post("/orders", status_code=201)
def submit(
    fund_id: str,
    body: OrderRequest,
    request: Request,
    principal: Principal = Depends(permission_dependency("orders.submit")),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
) -> dict[str, object]:
    key = require_key(idempotency_key)
    body_data = body.model_dump(mode="json")
    digest = payload_hash(body_data)
    security = request.app.state.container.security
    if security is None:
        from hermes_capital.api.errors import ServiceNotReady

        raise ServiceNotReady("The API security store is unavailable.")
    replay = replay_or_none(
        security,
        principal_id=principal.principal_id,
        fund_id=fund_id,
        operation="ORDER_SUBMIT",
        key=key,
        body_hash=digest,
    )
    if replay is not None:
        return replay
    result = request.app.state.container.financial.submit_order(principal, fund_id, body, key)
    response = envelope(
        safe_value(result.to_dict()), request_id=request_id(request), environment=_env(request)
    )
    security.store_idempotency(
        principal_id=principal.principal_id,
        fund_id=fund_id,
        operation="ORDER_SUBMIT",
        key=key,
        payload_hash=digest,
        status_code=201,
        response=response,
        resource_type="order",
        resource_id=result.order_id,
    )
    return response


@router.post("/orders/{order_id}/cancel")
def cancel(
    fund_id: str,
    order_id: str,
    request: Request,
    body: CancellationRequest | None = Body(default=None),
    principal: Principal = Depends(permission_dependency("orders.cancel")),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
) -> dict[str, object]:
    key = require_key(idempotency_key)
    reason = "api-requested synthetic cancellation" if body is None else body.reason
    digest = payload_hash({"order_id": order_id, "reason": reason})
    security = request.app.state.container.security
    if security is None:
        from hermes_capital.api.errors import ServiceNotReady

        raise ServiceNotReady("The API security store is unavailable.")
    replay = replay_or_none(
        security,
        principal_id=principal.principal_id,
        fund_id=fund_id,
        operation="ORDER_CANCEL",
        key=key,
        body_hash=digest,
    )
    if replay is not None:
        return replay
    result = request.app.state.container.financial.cancel_order(
        principal, fund_id, order_id, key, reason
    )
    response = envelope(
        safe_value(result.to_dict()), request_id=request_id(request), environment=_env(request)
    )
    security.store_idempotency(
        principal_id=principal.principal_id,
        fund_id=fund_id,
        operation="ORDER_CANCEL",
        key=key,
        payload_hash=digest,
        status_code=200,
        response=response,
        resource_type="order",
        resource_id=order_id,
    )
    return response
