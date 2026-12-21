# Rapport M01 — Application Foundation

## Statut

**Implémenté et validé dans l'environnement uv du projet.**

L'exécution a été réalisée dans le dépôt de travail `/home/user/HermesCapital`. Aucun système extérieur, profil Hermes, installation Strata, navigateur, service ou tâche planifiée n'a été modifié.

## Fonctionnalités implémentées

- configuration applicative typée et validée avec Pydantic ;
- chargement YAML sûr pour application et fonds ;
- variables `HC_*` allowlistées ;
- environnements `development`, `test` et `experiment` ;
- chemins runtime isolés et résolution par `pathlib` ;
- horloge système UTC, horloge figée et conversion `Europe/Paris` ;
- identifiants UUID et références préfixées ;
- journalisation console/JSONL avec rotation et masquage ;
- hiérarchie d'exceptions applicatives ;
- SQLite avec foreign keys, WAL et busy timeout ;
- Alembic et migration `0001_initial` limitée aux tables techniques ;
- CLI `capital` : version, doctor, init, config validate/show, db status/upgrade ;
- tests unitaires et intégration hors ligne ;
- `uv.lock` généré ;
- documentation CLI et configuration.

## Tables de la migration M01

- `schema_metadata` ;
- `application_runs`.

Aucune table de portefeuille, d'ordre ou de ledger n'a été ajoutée.

## Validation réelle

| Commande | Résultat |
|---|---|
| `uv sync` | réussi |
| `uv run pytest` | **41 réussis** |
| `uv run ruff check .` | réussi |
| `uv run ruff format --check .` | réussi |
| `uv run mypy backend/src` | réussi, 28 fichiers |
| `capital version --json` | réussi |
| `capital config validate` | `VALID` |
| `capital init` | réussi |
| second `capital init` | réussi, idempotent |
| `capital db status --json` | révision `0001_initial`, WAL, foreign keys, intégrité OK |
| `capital doctor --json` | `READY` après initialisation |

## Versions utilisées

- Python : 3.13.18 ;
- uv : 0.14.0 ;
- pytest : 9.2.0 ;
- Ruff : 0.17.8 ;
- mypy : 2.5.0 ;
- SQLAlchemy : 2.1.10 ;
- Alembic : 1.20.1 ;
- Pydantic : 2.14.4 ;
- pydantic-settings : 2.16.4 ;
- Typer : 0.29.5 ;
- Rich : 14.3.4.

## Limites et écarts

- les scripts PowerShell n'ont pas pu être exécutés dans l'environnement Linux de l'agent ; ils restent écrits pour la cible Windows ;
- le diagnostic ne vérifie pas encore Strata ou Hermes, conformément au périmètre M01 ;
- aucune base `market`, `research`, `telemetry` ou `observer` n'est créée ;
- aucun portefeuille officiel, agent ou service permanent n'est démarré ;
- le runtime de développement créé pour la validation est ignoré par Git.

## Prochaine étape proposée

M02 — modélisation du monde financier : monnaies, instruments, listings, fonds, comptes et identifiants métier. Le ledger et le broker restent exclus jusqu'aux jalons M03 et M04.
