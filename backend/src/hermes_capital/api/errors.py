"""Controlled RFC 9457-compatible API errors."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ApiError(Exception):
    """Expected API failure whose details are safe for a caller."""

    status_code: int
    code: str
    title: str
    detail: str
    type_uri: str = "urn:hermes-capital:problem:api-error"
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        Exception.__init__(self, self.detail)

    def to_problem(self, request_id: str) -> dict[str, Any]:
        return {
            "type": self.type_uri,
            "title": self.title,
            "status": self.status_code,
            "code": self.code,
            "request_id": request_id,
            "detail": self.detail,
            **self.extra,
        }


class AuthenticationRequired(ApiError):
    """The request has no valid bearer credential."""

    def __init__(self, detail: str = "Authentication is required.") -> None:
        super().__init__(401, "AUTHENTICATION_REQUIRED", "Authentication required", detail)


class PermissionDenied(ApiError):
    """The principal lacks a permission or resource scope."""

    def __init__(self, detail: str = "The authenticated principal is not authorized.") -> None:
        super().__init__(403, "PERMISSION_DENIED", "Permission denied", detail)


class ResourceNotFound(ApiError):
    """A resource is absent or intentionally concealed by scope."""

    def __init__(self, detail: str = "The requested resource is unavailable.") -> None:
        super().__init__(404, "RESOURCE_NOT_FOUND", "Resource unavailable", detail)


class StateConflict(ApiError):
    """The requested state transition or idempotency replay conflicts."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(409, code, "State conflict", detail)


class ServiceNotReady(ApiError):
    """The application cannot safely serve the requested capability."""

    def __init__(self, detail: str = "The financial service is not ready.") -> None:
        super().__init__(503, "SERVICE_UNAVAILABLE", "Service unavailable", detail)


class UnsafeConfiguration(ApiError):
    """A host or service configuration violates local-only policy."""

    def __init__(self, detail: str) -> None:
        super().__init__(400, "UNSAFE_CONFIGURATION", "Unsafe configuration", detail)
