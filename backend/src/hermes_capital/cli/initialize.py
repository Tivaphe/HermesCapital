"""Explicit local environment initialization."""

from __future__ import annotations

from pathlib import Path

from hermes_capital.core.environment import EnvironmentName
from hermes_capital.core.exceptions import AuthorizationError
from hermes_capital.core.settings import ProjectSettings
from hermes_capital.infrastructure.database.migrations import upgrade_database


def initialize_environment(settings: ProjectSettings, *, confirm_experiment: bool = False) -> None:
    """Create directories and apply migrations for one explicit environment."""

    if settings.environment is EnvironmentName.EXPERIMENT and not confirm_experiment:
        raise AuthorizationError(
            "Experiment initialization requires explicit confirmation.",
            details={"required_flag": "--confirm-experiment"},
        )

    settings.paths.ensure_directories()
    upgrade_database(settings.project_root, settings.paths.capital_database)


def initialized_database_path(settings: ProjectSettings) -> Path:
    """Return the database path without creating it."""

    return settings.paths.capital_database
