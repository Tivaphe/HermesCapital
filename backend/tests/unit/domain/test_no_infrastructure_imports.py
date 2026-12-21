from pathlib import Path


def test_domain_source_has_no_infrastructure_imports() -> None:
    root = Path(__file__).parents[3] / "src" / "hermes_capital" / "domain"
    forbidden = ("sqlalchemy", "pydantic", "fastapi", "typer", "requests", "httpx")

    for path in root.rglob("*.py"):
        for line in path.read_text(encoding="utf-8").lower().splitlines():
            stripped = line.strip()
            if stripped.startswith("import ") or stripped.startswith("from "):
                assert not any(name in stripped for name in forbidden), path
