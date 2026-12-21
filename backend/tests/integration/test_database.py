from pathlib import Path

import pytest

sqlalchemy = pytest.importorskip("sqlalchemy")
pytest.importorskip("alembic")

from hermes_capital.infrastructure.database.health import inspect_database  # noqa: E402
from hermes_capital.infrastructure.database.migrations import upgrade_database  # noqa: E402


def test_database_upgrade_is_idempotent(tmp_path: Path) -> None:
    project_root = Path(__file__).parents[3]
    database_path = tmp_path / "databases" / "capital.sqlite3"

    upgrade_database(project_root, database_path)
    upgrade_database(project_root, database_path)
    status = inspect_database(project_root, database_path)

    assert status.exists is True
    assert status.current_revision == "0006_api_security"
    assert status.head_revision == "0006_api_security"
    assert status.journal_mode == "wal"
    assert status.foreign_keys is True
    assert status.integrity == "ok"
