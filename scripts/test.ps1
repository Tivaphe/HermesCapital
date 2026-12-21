# NOT_TESTED — PowerShell/Windows native execution unavailable in the current Linux sandbox.
# Hermes Capital — validation entry point
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root

try {
    uv run pytest
    if ($LASTEXITCODE -ne 0) { throw "Pytest failed." }

    uv run ruff check .
    if ($LASTEXITCODE -ne 0) { throw "Ruff failed." }

    uv run ruff format --check .
    if ($LASTEXITCODE -ne 0) { throw "Ruff format check failed." }

    uv run mypy backend/src
    if ($LASTEXITCODE -ne 0) { throw "Type checking failed." }
}
finally {
    Pop-Location
}
