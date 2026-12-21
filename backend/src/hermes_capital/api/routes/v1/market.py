"""Authenticated, offline-first M06 market evidence endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from hermes_capital.api.dependencies import permission_dependency, request_id
from hermes_capital.api.security.models import Principal
from hermes_capital.api.serialization import envelope, safe_value

router = APIRouter(prefix="/market", tags=["market"])


def _env(request: Request) -> str:
    return str(request.app.state.container.settings.environment.value)


@router.get("/providers")
def providers(
    request: Request,
    principal: Principal = Depends(permission_dependency("market.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.market_providers()
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/capabilities")
def capabilities(
    request: Request,
    principal: Principal = Depends(permission_dependency("market.quality.read")),
) -> dict[str, object]:
    del principal
    data = {
        "mode": "OFFLINE",
        "network_enabled": False,
        "providers": request.app.state.container.financial.market_providers(),
        "limitations": ["LIVE_NOT_VERIFIED", "NO_IMPLICIT_REFRESH", "NO_PROVIDER_CREDENTIALS"],
    }
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/quality")
def quality(
    request: Request,
    principal: Principal = Depends(permission_dependency("market.quality.read")),
) -> dict[str, object]:
    del principal
    data = request.app.state.container.financial.market_summary()
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/issues")
def issues(
    request: Request,
    principal: Principal = Depends(permission_dependency("market.quality.read")),
    limit: int = Query(100, ge=1, le=200),
) -> dict[str, object]:
    del principal
    data = request.app.state.container.financial.market_issues()[:limit]
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/listings/{listing_id}/quote")
def quote(
    listing_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("market.read")),
) -> dict[str, object]:
    del principal
    rows = request.app.state.container.financial.market_observations(listing_id=listing_id, limit=1)
    data = None if not rows else rows[-1]
    return envelope(
        data,
        request_id=request_id(request),
        environment=_env(request),
        quality=None if data is None else str(data.get("quality", {}).get("valuation", "UNKNOWN")),
    )


@router.get("/listings/{listing_id}/history")
def history(
    listing_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("market.read")),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, object]:
    del principal
    data = request.app.state.container.financial.market_observations(
        listing_id=listing_id, limit=limit
    )
    return envelope(
        [safe_value(item) for item in data],
        request_id=request_id(request),
        environment=_env(request),
    )
