"""Testable FastAPI application factory for the local Financial Core API."""

from __future__ import annotations

import logging
import re
import time
import uuid
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from hermes_capital.api.errors import ApiError, UnsafeConfiguration
from hermes_capital.api.security.models import AuditResult, Principal
from hermes_capital.api.security.service import SecurityService
from hermes_capital.core.clock import Clock, SystemClock
from hermes_capital.core.exceptions import HermesCapitalError
from hermes_capital.core.settings import ProjectSettings
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.services.application.financial import FinancialCoreService
from hermes_capital.services.broker.exceptions import (
    BrokerError,
    BrokerIdempotencyConflictError,
    BrokerOrderNotFoundError,
    BrokerTerminalOrderError,
)
from hermes_capital.version import DISPLAY_VERSION

_REQUEST_ID = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


@dataclass(frozen=True, slots=True)
class ApplicationDependencies:
    """Explicit injectable API dependencies; no global financial singleton exists."""

    clock: Clock | None = None
    listings: Mapping[str, Any] = field(default_factory=dict)
    sessions: Mapping[str, Any] = field(default_factory=dict)
    financial: FinancialCoreService | None = None
    valuation_compute: Callable[[str, Any], dict[str, Any]] | None = None


class ApplicationContainer:
    """Resources owned by one FastAPI application instance."""

    def __init__(self, settings: ProjectSettings, dependencies: ApplicationDependencies) -> None:
        self.settings = settings
        self.clock = dependencies.clock or SystemClock()
        self.capital_engine = None
        if settings.paths.capital_database.is_file():
            self.capital_engine = create_sqlite_engine(settings.paths.capital_database)
        self.financial = dependencies.financial or FinancialCoreService(
            settings,
            self.clock,
            capital_engine=self.capital_engine,
            market_database=settings.paths.market_database,
            listings=dependencies.listings,
            sessions=dependencies.sessions,
            valuation_compute=dependencies.valuation_compute,
        )
        self.security = (
            None
            if self.capital_engine is None
            else SecurityService(self.capital_engine, self.clock)
        )

    def close(self) -> None:
        if self.financial is not None and self.financial.capital_engine is not self.capital_engine:
            self.financial.close()
        if self.capital_engine is not None:
            self.capital_engine.dispose()


class RequestBoundaryMiddleware(BaseHTTPMiddleware):
    """Enforce loopback host policy and safe request/response metadata."""

    def __init__(self, app: Any, *, allowed_hosts: frozenset[str]) -> None:
        super().__init__(app)
        self.allowed_hosts = allowed_hosts

    async def dispatch(self, request: Request, call_next: Any) -> Any:
        request_header = request.headers.get("X-Request-ID")
        request_id = (
            request_header
            if request_header and _REQUEST_ID.fullmatch(request_header)
            else str(uuid.uuid4())
        )
        request.state.request_id = request_id
        host = request.url.hostname or ""
        if host not in self.allowed_hosts:
            error = UnsafeConfiguration("Only explicitly configured loopback hosts are accepted.")
            return JSONResponse(
                error.to_problem(request_id),
                status_code=error.status_code,
                headers={
                    "X-Request-ID": request_id,
                    "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff",
                },
                media_type="application/problem+json",
            )
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            raise
        response.headers["X-Request-ID"] = request_id
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        duration_ms = (time.perf_counter() - started) * 1000
        response.headers["X-API-Duration-Ms"] = f"{duration_ms:.3f}"
        self._audit(request, response.status_code, duration_ms)
        return response

    def _audit(self, request: Request, status_code: int, duration_ms: float) -> None:
        """Persist a minimal structured event without changing the HTTP outcome."""

        if not request.url.path.startswith("/api/v1"):
            return
        container = getattr(request.app.state, "container", None)
        security = None if container is None else getattr(container, "security", None)
        if security is None:
            return
        principal = getattr(request.state, "principal", None)
        if principal is not None and not isinstance(principal, Principal):
            principal = None
        if status_code < 400:
            result = AuditResult.SUCCESS
        elif status_code in {401, 403}:
            result = AuditResult.DENIED
        elif status_code in {409, 422}:
            result = AuditResult.REJECTED
        else:
            result = AuditResult.FAILURE
        path_parameters = getattr(request, "path_params", {})
        try:
            security.audit(
                request_id=str(getattr(request.state, "request_id", "missing-request-id")),
                operation=f"{request.method} {request.url.path}",
                result=result,
                duration_ms=Decimal(f"{duration_ms:.3f}"),
                principal=principal,
                fund_id=None
                if path_parameters.get("fund_id") is None
                else str(path_parameters["fund_id"]),
                resource_id=None
                if path_parameters.get("order_id") is None
                else str(path_parameters["order_id"]),
                error_code=None if status_code < 400 else f"HTTP_{status_code}",
            )
        except Exception:
            logger = logging.getLogger("hermes_capital.api")
            logger.debug("API audit persistence failed", exc_info=True)


def _problem_response(request: Request, error: ApiError) -> JSONResponse:
    return JSONResponse(
        error.to_problem(str(getattr(request.state, "request_id", "missing-request-id"))),
        status_code=error.status_code,
        headers={"Cache-Control": "no-store"},
        media_type="application/problem+json",
    )


def create_app(
    settings: ProjectSettings,
    dependencies: ApplicationDependencies | None = None,
) -> FastAPI:
    """Build one local-only API instance without migrating or mutating finance."""

    resolved_dependencies = dependencies or ApplicationDependencies()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        app.state.container.close()

    app = FastAPI(
        title="Hermes Capital Financial Core API",
        version=DISPLAY_VERSION,
        description="Authenticated local synthetic/PAPER financial access layer.",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.container = ApplicationContainer(settings, resolved_dependencies)
    allowed_hosts = {"127.0.0.1", "localhost", "::1"}
    if settings.environment.value == "test":
        allowed_hosts.add("testserver")
    app.add_middleware(RequestBoundaryMiddleware, allowed_hosts=frozenset(allowed_hosts))

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        return _problem_response(request, exc)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        del exc
        error = ApiError(
            422,
            "REQUEST_VALIDATION_ERROR",
            "Request validation failed",
            "The request does not satisfy the documented API contract.",
        )
        return _problem_response(request, error)

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        error = ApiError(exc.status_code, "HTTP_ERROR", "HTTP request failed", str(exc.detail))
        return _problem_response(request, error)

    @app.exception_handler(BrokerError)
    async def broker_error_handler(request: Request, exc: BrokerError) -> JSONResponse:
        status = 422
        if isinstance(exc, BrokerIdempotencyConflictError):
            status = 409
        elif isinstance(exc, BrokerOrderNotFoundError):
            status = 404
        elif isinstance(exc, BrokerTerminalOrderError):
            status = 409
        error = ApiError(
            status,
            exc.reason_code or exc.code,
            "Paper broker operation rejected",
            str(exc),
        )
        return _problem_response(request, error)

    @app.exception_handler(HermesCapitalError)
    async def domain_error_handler(request: Request, exc: HermesCapitalError) -> JSONResponse:
        error = ApiError(
            503
            if exc.code in {"DATABASE_ERROR", "MIGRATION_ERROR", "SERVICE_UNAVAILABLE"}
            else 422,
            exc.code,
            "Financial service error",
            str(exc),
        )
        return _problem_response(request, error)

    logger = logging.getLogger("hermes_capital.api")

    @app.exception_handler(Exception)
    async def internal_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled API failure", extra={"request_id": request.state.request_id})
        del exc
        error = ApiError(
            500, "INTERNAL_ERROR", "Internal server error", "The request failed safely."
        )
        return _problem_response(request, error)

    from hermes_capital.api.routes.health import router as health_router
    from hermes_capital.api.routes.v1.capabilities import router as capabilities_router
    from hermes_capital.api.routes.v1.corporate_actions import router as corporate_actions_router
    from hermes_capital.api.routes.v1.funds import router as funds_router
    from hermes_capital.api.routes.v1.market import router as market_router
    from hermes_capital.api.routes.v1.orders import router as orders_router
    from hermes_capital.api.routes.v1.system import router as system_router
    from hermes_capital.api.routes.v1.valuations import router as valuations_router

    app.include_router(health_router)
    app.include_router(system_router, prefix="/api/v1")
    app.include_router(capabilities_router, prefix="/api/v1")
    app.include_router(funds_router, prefix="/api/v1")
    app.include_router(valuations_router, prefix="/api/v1")
    app.include_router(orders_router, prefix="/api/v1")
    app.include_router(market_router, prefix="/api/v1")
    app.include_router(corporate_actions_router, prefix="/api/v1")
    return app
