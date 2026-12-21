"""Read-only valuation snapshots and explicitly controlled computation."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query, Request

from hermes_capital.api.dependencies import permission_dependency, request_id
from hermes_capital.api.errors import StateConflict
from hermes_capital.api.idempotency import payload_hash, replay_or_none, require_key
from hermes_capital.api.schemas.valuations import ValuationComputeRequest
from hermes_capital.api.security.models import Principal
from hermes_capital.api.serialization import envelope, safe_value

router = APIRouter(prefix="/funds/{fund_id}/valuations", tags=["valuations"])


def _env(request: Request) -> str:
    return str(request.app.state.container.settings.environment.value)


@router.get("/latest")
def latest(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("valuations.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.portfolio_summary(principal, fund_id)
    return envelope(
        data,
        request_id=request_id(request),
        environment=_env(request),
        quality=str(data.get("quality")),
        issues=data.get("issues", []),
    )


@router.get("")
def list_valuations(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("valuations.read")),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, object]:
    rows = request.app.state.container.financial.valuations(principal, fund_id, limit=limit)
    output = []
    for row in rows:
        output.append(
            {
                "snapshot_id": row["snapshot_id"],
                "request_id": row["request_id"],
                "valuation_as_of": row["valuation_as_of"],
                "knowledge_cutoff": row["knowledge_cutoff"],
                "generated_at": row["generated_at"],
                "accounting_revision": row["accounting_revision"],
                "status": row["status"],
                "completeness": row["completeness"],
                "nav": row["nav_text"],
                "gross_assets": row["gross_assets_text"],
            }
        )
    return envelope(output, request_id=request_id(request), environment=_env(request))


@router.get("/{valuation_id}/evidence")
def evidence(
    fund_id: str,
    valuation_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("valuations.read")),
) -> dict[str, object]:
    row = request.app.state.container.financial.valuation_snapshot(principal, fund_id, valuation_id)
    return envelope(
        safe_value(row.get("evidence", [])),
        request_id=request_id(request),
        environment=_env(request),
    )


@router.get("/{valuation_id}")
def get_valuation(
    fund_id: str,
    valuation_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("valuations.read")),
) -> dict[str, object]:
    row = request.app.state.container.financial.valuation_snapshot(principal, fund_id, valuation_id)
    return envelope(
        safe_value(row),
        request_id=request_id(request),
        environment=_env(request),
        quality=str(row["status"]),
    )


@router.post("/compute")
def compute(
    fund_id: str,
    body: ValuationComputeRequest,
    request: Request,
    principal: Principal = Depends(permission_dependency("valuations.compute")),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
) -> dict[str, object]:
    key = require_key(idempotency_key)
    data = body.model_dump(mode="json")
    digest = payload_hash(data)
    security = request.app.state.container.security
    if security is None:
        raise StateConflict("SECURITY_UNAVAILABLE", "The API security store is unavailable.")
    replay = replay_or_none(
        security,
        principal_id=principal.principal_id,
        fund_id=fund_id,
        operation="VALUATION_COMPUTE",
        key=key,
        body_hash=digest,
    )
    if replay is not None:
        return replay
    result = request.app.state.container.financial.compute_valuation(principal, fund_id, body)
    response = envelope(
        safe_value(result), request_id=request_id(request), environment=_env(request)
    )
    security.store_idempotency(
        principal_id=principal.principal_id,
        fund_id=fund_id,
        operation="VALUATION_COMPUTE",
        key=key,
        payload_hash=digest,
        status_code=200,
        response=response,
        resource_type="valuation",
        resource_id=str(result.get("snapshot_id", "")) if isinstance(result, dict) else None,
    )
    return response
