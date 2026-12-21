from pathlib import Path

import pytest

from hermes_capital.core.environment import EnvironmentName, parse_environment
from hermes_capital.core.exceptions import ConfigurationError
from hermes_capital.core.paths import build_runtime_paths


def test_default_environment_is_development() -> None:
    assert parse_environment(None) is EnvironmentName.DEVELOPMENT


def test_environment_is_case_insensitive() -> None:
    assert parse_environment("TEST") is EnvironmentName.TEST


def test_unknown_environment_is_rejected() -> None:
    with pytest.raises(ConfigurationError):
        parse_environment("production")


def test_runtime_paths_are_isolated_by_environment(tmp_path: Path) -> None:
    development = build_runtime_paths(tmp_path, "development")
    experiment = build_runtime_paths(tmp_path, "experiment")

    assert development.capital_database != experiment.capital_database
    assert development.environment_root.name == "development"
    assert experiment.observer_private.parent.name == "experiment"


def test_paths_are_not_created_by_resolution(tmp_path: Path) -> None:
    paths = build_runtime_paths(tmp_path, "test")

    assert not paths.environment_root.exists()


def test_runtime_directories_can_be_created_explicitly(tmp_path: Path) -> None:
    paths = build_runtime_paths(tmp_path, "test")

    paths.ensure_directories()

    assert all(path.is_dir() for path in paths.required_directories())
