"""Authenticated system and identity endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from hermes_capital.api.dependencies import current_principal, permission_dependency, request_id
from hermes_capital.api.security.models import Principal
from hermes_capital.api.serialization import envelope
from hermes_capital.version import DISPLAY_VERSION, __version__

router = APIRouter(tags=["system"])


@router.get("/system/version")
def version(
    request: Request,
    principal: Principal = Depends(permission_dependency("system.read")),
) -> dict[str, object]:
    del principal
    container = request.app.state.container
    return envelope(
        {
            "application": "hermes-capital",
            "version": DISPLAY_VERSION,
            "python_version": __version__,
            "api_version": "v1",
            "simulation_only": True,
            "real_trading_enabled": False,
            "environment": container.settings.environment.value,
        },
        request_id=request_id(request),
        environment=container.settings.environment.value,
    )


@router.get("/system/status")
def status(
    request: Request,
    principal: Principal = Depends(permission_dependency("system.read")),
) -> dict[str, object]:
    del principal
    container = request.app.state.container
    return envelope(
        container.financial.database_status(),
        request_id=request_id(request),
        environment=container.settings.environment.value,
        quality="READY" if container.financial.ready else "UNAVAILABLE",
    )


@router.get("/system/openapi.json", include_in_schema=False)
def openapi_document(
    request: Request,
    principal: Principal = Depends(permission_dependency("system.read")),
) -> JSONResponse:
    del principal
    return JSONResponse(request.app.openapi())


@router.get("/system/me")
def me(
    request: Request,
    principal: Principal = Depends(current_principal),
) -> dict[str, object]:
    container = request.app.state.container
    return envelope(
        principal.public_dict(),
        request_id=request_id(request),
        environment=container.settings.environment.value,
    )
