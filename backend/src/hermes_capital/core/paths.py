"""Project and isolated runtime path handling."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from hermes_capital.core.environment import EnvironmentName, parse_environment
from hermes_capital.core.exceptions import ConfigurationError


@dataclass(frozen=True, slots=True)
class RuntimePaths:
    """Resolved paths for one project environment."""

    project_root: Path
    runtime_root: Path
    environment: EnvironmentName
    database_name: str = "capital.sqlite3"

    @property
    def environment_root(self) -> Path:
        return self.runtime_root / self.environment.value

    @property
    def databases(self) -> Path:
        return self.environment_root / "databases"

    @property
    def cache(self) -> Path:
        return self.environment_root / (
            "market_cache" if self.environment is EnvironmentName.EXPERIMENT else "cache"
        )

    @property
    def logs(self) -> Path:
        return self.environment_root / "logs"

    @property
    def reports(self) -> Path:
        return self.environment_root / "reports"

    @property
    def temp(self) -> Path:
        return self.environment_root / "temp"

    @property
    def agent_workspace(self) -> Path:
        return self.environment_root / "agent_workspace"

    @property
    def observer_private(self) -> Path:
        return self.environment_root / "observer_private"

    @property
    def backups(self) -> Path:
        return self.environment_root / "backups"

    @property
    def capital_database(self) -> Path:
        """Authoritative M03-M05 accounting database."""

        return self.databases / self.database_name

    @property
    def market_database(self) -> Path:
        """Independent M06 observation database; never the capital database."""

        return self.databases / "market.sqlite3"

    def required_directories(self) -> tuple[Path, ...]:
        directories = [self.databases, self.cache, self.logs, self.reports, self.temp]
        if self.environment is EnvironmentName.EXPERIMENT:
            directories.extend((self.agent_workspace, self.observer_private, self.backups))
        return tuple(directories)

    def ensure_directories(self) -> None:
        """Create only directories belonging to this explicit environment."""

        for directory in self.required_directories():
            directory.mkdir(parents=True, exist_ok=True)

    def readiness(self) -> dict[str, bool]:
        """Return non-destructive directory readiness information."""

        return {str(path): path.is_dir() for path in self.required_directories()}


def resolve_runtime_root(project_root: Path, configured: str | Path) -> Path:
    """Resolve a configured runtime root relative to the project when needed."""

    value = Path(configured).expanduser()
    return value if value.is_absolute() else project_root / value


def build_runtime_paths(
    project_root: Path,
    environment: str | EnvironmentName | None,
    runtime_root: str | Path = "runtime",
    database_name: str = "capital.sqlite3",
) -> RuntimePaths:
    """Build paths without creating anything on disk."""

    root = project_root.expanduser().resolve()
    if not root.is_dir():
        raise ConfigurationError(f"Project root does not exist: {root}")

    environment_name = parse_environment(environment)
    resolved_runtime = resolve_runtime_root(root, runtime_root).resolve()
    return RuntimePaths(root, resolved_runtime, environment_name, database_name)


def find_project_root(start: Path | None = None) -> Path:
    """Find a project root from a current directory or source checkout."""

    candidates: list[Path] = []
    if start is not None:
        candidates.append(start.expanduser().resolve())
    else:
        candidates.append(Path.cwd().resolve())

    package_root = Path(__file__).resolve()
    candidates.extend(package_root.parents)

    seen: set[Path] = set()
    for candidate in candidates:
        for current in (candidate, *candidate.parents):
            if current in seen:
                continue
            seen.add(current)
            if (current / "pyproject.toml").is_file() and (
                current / "config" / "defaults" / "fund.yaml"
            ).is_file():
                return current

    raise ConfigurationError(
        "Unable to locate the Hermes Capital project root. "
        "Use --project-root or run the command from the repository."
    )
