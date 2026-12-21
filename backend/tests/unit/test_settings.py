from pathlib import Path

import pytest

from hermes_capital.core.exceptions import ConfigurationError
from hermes_capital.core.settings import load_project_settings


def test_reference_configuration_is_valid() -> None:
    settings = load_project_settings(Path(__file__).parents[3])

    assert settings.application.environment.value == "development"
    assert settings.fund.fund.mode == "paper"
    assert settings.fund.fund.base_currency == "EUR"


def test_environment_override_is_explicit_and_typed(tmp_path: Path) -> None:
    project_root = Path(__file__).parents[3]
    settings = load_project_settings(
        project_root,
        environ={"HC_ENVIRONMENT": "test", "HC_CORE_PORT": "8876"},
        runtime_root_override=tmp_path / "runtime with spaces",
    )

    assert settings.application.environment.value == "test"
    assert settings.application.core_port == 8876
    assert settings.paths.runtime_root == (tmp_path / "runtime with spaces").resolve()


def test_live_mode_is_rejected(tmp_path: Path) -> None:
    project_root = tmp_path
    (project_root / "config" / "defaults").mkdir(parents=True)
    (project_root / "config" / "defaults" / "application.yaml").write_text(
        "application:\n  environment: development\n", encoding="utf-8"
    )
    (project_root / "config" / "defaults" / "fund.yaml").write_text(
        """fund:
  name: Test
  mode: live
  initial_capital: '10000.00'
  base_currency: EUR
  timezone: Europe/Paris
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError):
        load_project_settings(project_root)


def test_negative_capital_is_rejected(tmp_path: Path) -> None:
    project_root = tmp_path
    (project_root / "config" / "defaults").mkdir(parents=True)
    (project_root / "config" / "defaults" / "application.yaml").write_text(
        "application:\n  environment: development\n", encoding="utf-8"
    )
    (project_root / "config" / "defaults" / "fund.yaml").write_text(
        """fund:
  name: Test
  mode: paper
  initial_capital: '-1.00'
  base_currency: EUR
  timezone: Europe/Paris
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError):
        load_project_settings(project_root)
