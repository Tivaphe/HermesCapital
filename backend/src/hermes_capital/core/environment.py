"""Application environment names and parsing."""

from __future__ import annotations

from enum import StrEnum

from hermes_capital.core.exceptions import ConfigurationError


class EnvironmentName(StrEnum):
    """Supported isolated runtime environments."""

    DEVELOPMENT = "development"
    TEST = "test"
    EXPERIMENT = "experiment"


def parse_environment(value: str | EnvironmentName | None) -> EnvironmentName:
    """Parse an explicit environment, defaulting safely to development."""

    if value is None:
        return EnvironmentName.DEVELOPMENT

    if isinstance(value, EnvironmentName):
        return value

    try:
        return EnvironmentName(value.strip().lower())
    except ValueError as exc:
        allowed = ", ".join(item.value for item in EnvironmentName)
        raise ConfigurationError(
            f"Unknown environment {value!r}; expected one of: {allowed}.",
            details={"value": value, "allowed": [item.value for item in EnvironmentName]},
        ) from exc
