"""Reproducible OpenAPI contract checks for M08."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hermes_capital.api.application import create_app
from hermes_capital.core.settings import load_project_settings

PROJECT_ROOT = Path(__file__).parents[4]
CONTRACT_PATH = PROJECT_ROOT / "docs" / "contracts" / "openapi" / "v1.json"


def test_openapi_artifact_matches_factory_and_contains_no_credential() -> None:
    expected: dict[str, Any] = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    app = create_app(load_project_settings(PROJECT_ROOT))
    try:
        assert app.openapi() == expected
    finally:
        app.state.container.close()
    assert "bearerAuth" in expected["components"]["securitySchemes"]
    assert "hc_local_" not in json.dumps(expected, ensure_ascii=False)
    assert "/api/v1/system/openapi.json" not in expected["paths"]
