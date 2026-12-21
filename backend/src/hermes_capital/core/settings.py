"""Typed, validated application and fund configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

try:  # pydantic-settings is a declared dependency; fallback keeps diagnostics importable.
    from pydantic_settings import BaseSettings, SettingsConfigDict
except ImportError:  # pragma: no cover - exercised only in minimal development images.
    BaseSettings = BaseModel  # type: ignore[misc,assignment]
    SettingsConfigDict = None  # type: ignore[assignment,misc]

from hermes_capital.core.environment import EnvironmentName, parse_environment
from hermes_capital.core.exceptions import ConfigurationError
from hermes_capital.core.paths import RuntimePaths, build_runtime_paths


class EnvironmentOverrides(BaseSettings):
    """Allowlisted HC_* environment overrides."""

    if SettingsConfigDict is not None:
        model_config = SettingsConfigDict(env_prefix="HC_", extra="ignore")
    else:
        model_config = ConfigDict(extra="ignore")  # type: ignore[assignment]

    environment: str | None = None
    runtime_dir: str | None = None
    core_host: str | None = None
    core_port: int | None = None
    observer_host: str | None = None
    observer_port: int | None = None
    strata_url: str | None = None
    enable_network_providers: bool | None = None
    enable_agent: bool | None = None


class ApplicationConfig(BaseModel):
    """Configuration that controls the local application foundation."""

    model_config = ConfigDict(extra="forbid")

    name: str = "Hermes Capital"
    environment: EnvironmentName = EnvironmentName.DEVELOPMENT
    runtime_dir: str = "runtime"
    core_host: str = "127.0.0.1"
    core_port: int = Field(default=8766, ge=1, le=65535)
    observer_host: str = "127.0.0.1"
    observer_port: int = Field(default=8765, ge=1, le=65535)
    strata_url: str = "http://127.0.0.1:8080/v1"
    enable_network_providers: bool = False
    enable_agent: bool = False
    logging_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_name: str = "capital.sqlite3"

    @field_validator("core_host", "observer_host")
    @classmethod
    def validate_loopback_host(cls, value: str) -> str:
        if value not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Development services must bind to a loopback host")
        return value

    @field_validator("runtime_dir")
    @classmethod
    def validate_runtime_dir(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("runtime_dir must be a non-empty path")
        return value

    @field_validator("database_name")
    @classmethod
    def validate_database_name(cls, value: str) -> str:
        if not value.strip() or Path(value).is_absolute() or Path(value).name != value:
            raise ValueError("database_name must be a non-empty file name")
        return value

    @field_validator("strata_url")
    @classmethod
    def validate_local_strata_url(cls, value: str) -> str:
        if not value.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]")):
            raise ValueError("Strata must be configured as a local HTTP endpoint")
        return value

    @model_validator(mode="after")
    def validate_ports(self) -> ApplicationConfig:
        if self.core_port == self.observer_port:
            raise ValueError("Core and observer ports must be different")
        return self


class FundCoreConfig(BaseModel):
    """Critical fund fields validated at the application boundary."""

    model_config = ConfigDict(extra="allow")

    name: str
    mode: Literal["paper"]
    initial_capital: Decimal = Field(gt=Decimal("0"))
    base_currency: str
    timezone: str
    language: str = "fr"
    allow_external_deposits: bool = False
    allow_capital_reset: bool = False
    allow_negative_balance: bool = False

    @field_validator("base_currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        if len(value) != 3 or not value.isascii() or not value.isalpha() or not value.isupper():
            raise ValueError("base_currency must be a three-letter uppercase code")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown timezone: {value}") from exc
        return value

    @field_validator("mode")
    @classmethod
    def validate_paper_mode(cls, value: str) -> str:
        if value != "paper":
            raise ValueError("Only paper mode is supported")
        return value


class FundConfiguration(BaseModel):
    """Full fund configuration, allowing future sections without losing them."""

    model_config = ConfigDict(extra="allow")

    schema_version: int = Field(default=1, ge=1)
    fund: FundCoreConfig


class MarketDataConfig(BaseModel):
    """Bounded public-market transport policy loaded from market_data.yaml."""

    model_config = ConfigDict(extra="forbid")

    network_enabled: bool = False
    network_environment_lock: str = "HC_ENABLE_NETWORK_PROVIDERS"
    database_name: str = "market.sqlite3"
    cache_mode: str = "CACHE_ONLY"
    default_mode: str = "OFFLINE"
    request_timeout_seconds: float = Field(default=10.0, ge=0.1, le=60.0)
    max_retries: int = Field(default=2, ge=0, le=5)
    max_response_bytes: int = Field(default=1_048_576, ge=1_024, le=10_000_000)
    max_redirects: int = Field(default=2, ge=0, le=5)
    max_concurrency: int = Field(default=2, ge=1, le=16)
    min_request_interval_seconds: float = Field(default=0.05, ge=0.0, le=60.0)
    deduplication_seconds: float = Field(default=1.0, ge=0.0, le=60.0)
    circuit_failure_threshold: int = Field(default=3, ge=1, le=10)
    circuit_recovery_seconds: float = Field(default=30.0, ge=0.0, le=3_600.0)
    retry_after_respected: bool = True
    cache_ttl_seconds: int = Field(default=300, ge=0, le=86_400)
    providers: dict[str, list[str]] = Field(default_factory=dict)
    freshness_seconds: dict[str, int] = Field(default_factory=dict)
    execution_requires: tuple[str, ...] = ()
    live_probes: dict[str, object] = Field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ProjectSettings:
    """Resolved settings bundle used by commands and services."""

    project_root: Path
    application: ApplicationConfig
    fund: FundConfiguration
    paths: RuntimePaths
    market_data: MarketDataConfig

    @property
    def environment(self) -> EnvironmentName:
        return self.application.environment

    def public_dict(self) -> dict[str, Any]:
        """Return a JSON-safe, non-secret configuration view."""

        return {
            "application": self.application.model_dump(mode="json"),
            "fund": self.fund.model_dump(mode="json"),
            "market_data": self.market_data.model_dump(mode="json"),
            "paths": {
                "project_root": str(self.project_root),
                "runtime_root": str(self.paths.runtime_root),
                "environment_root": str(self.paths.environment_root),
                "capital_database": str(self.paths.capital_database),
                "market_database": str(self.paths.market_database),
            },
        }


class SettingsLoader:
    """Load safe YAML and allowlisted environment overrides."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root.expanduser().resolve()

    def load(
        self,
        *,
        environment: str | EnvironmentName | None = None,
        runtime_root_override: str | Path | None = None,
        environ: dict[str, str] | None = None,
    ) -> ProjectSettings:
        application_data = self._load_yaml("config/defaults/application.yaml")
        fund_data = self._load_yaml("config/defaults/fund.yaml")
        market_data = self._load_yaml("config/defaults/market_data.yaml")

        application_values = dict(application_data.get("application", application_data))
        environment_values = self._read_environment(environ)

        requested_environment = (
            environment_values.environment
            or environment
            or application_values.get("environment", EnvironmentName.DEVELOPMENT.value)
        )
        selected_environment = parse_environment(requested_environment)
        application_values["environment"] = selected_environment.value

        mapping = {
            "runtime_dir": "runtime_dir",
            "core_host": "core_host",
            "core_port": "core_port",
            "observer_host": "observer_host",
            "observer_port": "observer_port",
            "strata_url": "strata_url",
            "enable_network_providers": "enable_network_providers",
            "enable_agent": "enable_agent",
        }
        for field_name, override in environment_values.model_dump(exclude_none=True).items():
            if field_name == "environment":
                continue
            application_values[mapping[field_name]] = override

        if runtime_root_override is not None:
            application_values["runtime_dir"] = str(runtime_root_override)

        try:
            application = ApplicationConfig.model_validate(application_values)
            fund = FundConfiguration.model_validate(fund_data)
            market = MarketDataConfig.model_validate(market_data.get("market_data", market_data))
            paths = build_runtime_paths(
                self.project_root,
                selected_environment,
                application.runtime_dir,
                application.database_name,
            )
        except Exception as exc:
            if isinstance(exc, ConfigurationError):
                raise
            raise ConfigurationError(
                "Configuration validation failed.",
                details={"error": str(exc)},
            ) from exc

        return ProjectSettings(self.project_root, application, fund, paths, market)

    def _load_yaml(self, relative_path: str) -> dict[str, Any]:
        path = self.project_root / relative_path
        if not path.is_file():
            raise ConfigurationError(f"Configuration file not found: {path}")
        try:
            with path.open("r", encoding="utf-8") as handle:
                data = yaml.safe_load(handle) or {}
        except yaml.YAMLError as exc:
            raise ConfigurationError(
                f"Invalid YAML in {path}", details={"error": str(exc)}
            ) from exc
        if not isinstance(data, dict):
            raise ConfigurationError(f"Expected a mapping in {path}")
        return data

    @staticmethod
    def _read_environment(environ: dict[str, str] | None) -> EnvironmentOverrides:
        source = os.environ if environ is None else environ
        names = {
            "environment": "HC_ENVIRONMENT",
            "runtime_dir": "HC_RUNTIME_DIR",
            "core_host": "HC_CORE_HOST",
            "core_port": "HC_CORE_PORT",
            "observer_host": "HC_OBSERVER_HOST",
            "observer_port": "HC_OBSERVER_PORT",
            "strata_url": "HC_STRATA_URL",
            "enable_network_providers": "HC_ENABLE_NETWORK_PROVIDERS",
            "enable_agent": "HC_ENABLE_AGENT",
        }
        raw = {field: source[key] for field, key in names.items() if key in source}
        try:
            return EnvironmentOverrides.model_validate(raw)
        except Exception as exc:
            raise ConfigurationError(
                "Invalid HC_* environment override", details={"error": str(exc)}
            ) from exc


def load_project_settings(
    project_root: Path,
    *,
    environment: str | EnvironmentName | None = None,
    runtime_root_override: str | Path | None = None,
    environ: dict[str, str] | None = None,
) -> ProjectSettings:
    """Convenience wrapper for the project settings loader."""

    return SettingsLoader(project_root).load(
        environment=environment,
        runtime_root_override=runtime_root_override,
        environ=environ,
    )
