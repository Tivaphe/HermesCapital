"""Application bootstrap helpers shared by the CLI and future services."""

from __future__ import annotations

from logging import Logger
from pathlib import Path

from hermes_capital.core.logging import configure_logging
from hermes_capital.core.paths import find_project_root
from hermes_capital.core.settings import ProjectSettings, load_project_settings


def load_bootstrap_settings(
    project_root: Path | None = None,
    *,
    environment: str | None = None,
    runtime_root_override: str | Path | None = None,
) -> ProjectSettings:
    """Resolve the project root and load validated settings without side effects."""

    root = project_root.expanduser().resolve() if project_root is not None else find_project_root()
    return load_project_settings(
        root,
        environment=environment,
        runtime_root_override=runtime_root_override,
    )


def configure_application_logging(settings: ProjectSettings) -> Logger:
    """Configure logs after settings have been validated."""

    return configure_logging(
        settings.paths.logs,
        level=settings.application.logging_level,
    )
