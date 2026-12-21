"""Application version information."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

_FALLBACK_VERSION = "0.8.0.dev0"


def _source_version() -> str | None:
    """Read the repository version when running directly from a source checkout."""

    path = Path(__file__).resolve().parents[3] / "VERSION"
    if not path.is_file():
        return None
    raw = path.read_text(encoding="utf-8").strip()
    if raw.endswith("-dev"):
        return f"{raw[:-4]}.dev0"
    return raw or None


try:
    __version__ = _source_version() or version("hermes-capital")
except PackageNotFoundError:
    __version__ = _FALLBACK_VERSION

DISPLAY_VERSION = __version__.replace(".dev0", "-dev")
