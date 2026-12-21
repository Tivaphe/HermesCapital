# M01 — Application Foundation

## Statut

**Terminé et vérifié.** Rapport détaillé : [`docs/reports/M01_REPORT.md`](../reports/M01_REPORT.md).

## Périmètre approuvé

Configuration Pydantic/YAML, environnements isolés, chemins `pathlib`, horloge injectable, UUID, logging structuré, exceptions, SQLite WAL, Alembic, migration technique, CLI et tests hors ligne.

## Périmètre explicitement exclu

Pas de portefeuille, broker, ordre financier, fournisseur de marché, fiscalité opérationnelle, dashboard, FastAPI, MCP, profil Hermes, cron, RAG, Learning Lab, Strategy Lab ou service Windows.

## Commandes de validation

```powershell
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy backend/src
uv run capital version
uv run capital doctor
uv run capital config validate
uv run capital init
uv run capital db status
```

Les résultats observés sont consignés dans le rapport. Un agent reprenant le projet doit lire `PROJECT_STATE.md` et ce rapport avant toute modification.
