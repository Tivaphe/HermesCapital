"""FastAPI dependency functions for request identity and scoped authorization."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, cast

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from hermes_capital.api.application import ApplicationContainer
from hermes_capital.api.errors import AuthenticationRequired, PermissionDenied, ResourceNotFound
from hermes_capital.api.security.models import Principal

bearer_scheme = HTTPBearer(scheme_name="bearerAuth", auto_error=False)


def container(request: Request) -> ApplicationContainer:
    """Return the per-application dependency container."""

    value = getattr(request.app.state, "container", None)
    if value is None:
        raise RuntimeError("API application container is not initialized")
    return cast(ApplicationContainer, value)


def request_id(request: Request) -> str:
    """Return the authoritative request identifier assigned by middleware."""

    return str(getattr(request.state, "request_id", "missing-request-id"))


def current_principal(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> Principal:
    """Authenticate the bearer token without accepting query-string credentials."""

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationRequired()
    token = credentials.credentials.strip()
    if not token or " " in token:
        raise AuthenticationRequired("The bearer credential is invalid.")
    app_container = container(request)
    if app_container.security is None:
        raise AuthenticationRequired(
            "Authentication is unavailable until the explicit API schema upgrade."
        )
    principal = app_container.security.authenticate(token, app_container.settings.environment.value)
    request.state.principal = principal
    return principal


def permission_dependency(permission: str) -> Callable[..., Principal]:
    """Create a dependency enforcing one server-side permission."""

    def _dependency(
        request: Request,
        principal: Annotated[Principal, Depends(current_principal)],
    ) -> Principal:
        fund_id = request.path_params.get("fund_id")
        account_id = request.path_params.get("account_id")
        if request.app.state.container.security is None:
            raise PermissionDenied()
        if fund_id is not None and not principal.can_access_fund(str(fund_id)):
            raise ResourceNotFound()
        if account_id is not None and not principal.can_access_account(str(account_id)):
            raise ResourceNotFound()
        request.app.state.container.security.authorize(
            principal, permission, fund_id=fund_id, account_id=account_id
        )
        return principal

    return _dependency
