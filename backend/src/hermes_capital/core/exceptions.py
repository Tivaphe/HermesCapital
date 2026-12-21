"""Application-specific exception hierarchy."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class HermesCapitalError(Exception):
    """Base class for expected application errors."""

    code = "HERMES_CAPITAL_ERROR"

    def __init__(self, message: str, *, details: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = dict(details or {})

    def __str__(self) -> str:
        return self.message


class ConfigurationError(HermesCapitalError):
    """The application configuration is missing or invalid."""

    code = "CONFIGURATION_ERROR"


class StorageError(HermesCapitalError):
    """A local storage operation failed."""

    code = "STORAGE_ERROR"


class DatabaseError(StorageError):
    """A database operation failed."""

    code = "DATABASE_ERROR"


class MigrationError(DatabaseError):
    """A database migration operation failed."""

    code = "MIGRATION_ERROR"


class ValidationError(HermesCapitalError):
    """A domain or application input failed validation."""

    code = "VALIDATION_ERROR"


class DataUnavailableError(HermesCapitalError):
    """Required data is unavailable or too stale for the operation."""

    code = "DATA_UNAVAILABLE"


class ServiceUnavailableError(HermesCapitalError):
    """An optional external service is unavailable."""

    code = "SERVICE_UNAVAILABLE"


class AuthorizationError(HermesCapitalError):
    """An operation is not authorized in the current boundary."""

    code = "AUTHORIZATION_ERROR"
