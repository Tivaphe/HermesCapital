"""Foreground loopback server entry point for ``capital-core``."""

from __future__ import annotations

import uvicorn

from hermes_capital.api.application import create_app
from hermes_capital.core.paths import find_project_root
from hermes_capital.core.settings import load_project_settings


def main() -> None:
    """Run one explicit loopback worker; no migration or background install occurs."""

    root = find_project_root()
    settings = load_project_settings(root)
    app = create_app(settings)
    uvicorn.run(
        app,
        host=settings.application.core_host,
        port=settings.application.core_port,
        workers=1,
        reload=False,
        access_log=False,
        proxy_headers=False,
    )
