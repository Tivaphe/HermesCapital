# M02 — Financial Domain Modeling

## Statut

**M02_COMPLETE_WITH_RESERVATIONS** — implémenté dans le dépôt de travail et validé hors ligne. Le rapport détaillé est [`docs/reports/M02_REPORT.md`](../reports/M02_REPORT.md).

## Périmètre réalisé

- identifiants métier préfixés sur UUID ;
- `Decimal`, précision locale et arrondis explicites ;
- `Money`, `Quantity`, `Percentage`, `Rate`, `BasisPoints` ;
- devises, registre et taux de change ;
- provenance, disponibilité et fenêtre de validité ;
- instruments, identifiants, classifications, cryptoactifs ;
- places, listings, unités de cotation et prix ;
- éligibilité contextualisée ;
- comptes, cash, positions, fonds et expériences ;
- mandats immuables, univers et restrictions ;
- politiques de risque, ESG et coûts ;
- adaptateur M01 vers graphe de domaine draft ;
- contrats JSON et fixtures synthétiques ;
- scénarios financiers déterministes ;
- documentation et ADR.

## Hors périmètre confirmé

Pas de ledger, broker, exécution, valorisation, fournisseur réseau, fiscalité opérationnelle, API, dashboard, MCP, Hermes, Strata ou migration ORM financière.

## Validation

```text
uv run pytest                         136 passed
uv run ruff check .                   passed
uv run ruff format --check .          passed
uv run mypy backend/src               passed
```

Les scripts PowerShell n'ont pas été exécutés dans l'environnement Linux de l'agent. Aucun commit automatique n'a été créé.
