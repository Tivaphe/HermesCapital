"""Configuration CLI operations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from hermes_capital.core.settings import ProjectSettings, load_project_settings


def load_for_cli(project_root: Path, environment: str | None = None) -> ProjectSettings:
    """Load settings for a CLI command without creating runtime data."""

    return load_project_settings(project_root, environment=environment)


def validate_configuration(project_root: Path, environment: str | None = None) -> ProjectSettings:
    """Validate and return settings."""

    return load_for_cli(project_root, environment)


def public_configuration(project_root: Path, environment: str | None = None) -> dict[str, Any]:
    """Return the non-secret configuration view."""

    return load_for_cli(project_root, environment).public_dict()
