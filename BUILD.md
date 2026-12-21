# Build, installation et validation

## Statut

Hermes Capital est un laboratoire local, offline-first et synthétique. M03, M04, M05, M06, M06.1 et M07.1 sont terminés avec réserves explicites. M08 est autorisé et implémenté pour l'API HTTP locale, authentifiée, versionnée, offline/PAPER et documentée ; M09 et les fonctionnalités ultérieures restent interdits.

Le développement utilise Python 3.13 et un environnement dédié `.venv/`. Le runtime, les bases, journaux, caches et artefacts de déploiement sont séparés du source et ne doivent pas être copiés dans une archive GitHub. Aucun service réel, réseau financier ou compte propriétaire n'est nécessaire.

## Développement et déploiement

Le développement est reproductible depuis la racine du projet avec `pathlib`, variables d'environnement explicites et bases temporaires. Le déploiement futur est une décision séparée : il devra fournir une destination, des secrets hors dépôt, des permissions OS et une stratégie de migration/backup validées. Une réussite dans le sandbox Linux ne prouve ni Windows natif ni une installation de production.

## Prérequis

Cible documentée : Python 3.13, `uv`, SQLite et Git. Le développement Linux/WSL est autorisé. Windows natif et PowerShell sont `NOT_TESTED` dans cette copie tant qu'ils ne sont pas exécutés sur Windows.

```powershell
Set-Location D:\HermesCapital
py -3.13 --version
uv --version
uv venv --python 3.13
uv sync
```

Cette procédure cible `D:\HermesCapital`; elle ne signifie pas que `/home/user/HermesCapital` est ce chemin.

## Validation offline observée

Depuis la racine de la copie avec l'environnement dédié activé :

```text
.venv/bin/pytest -q
.venv/bin/ruff check backend/src backend/tests backend/migrations
.venv/bin/ruff format --check backend/src backend/tests backend/migrations
.venv/bin/mypy backend/src
.venv/bin/python -m compileall -q backend/src backend/tests backend/migrations
.venv/bin/capital version --json
.venv/bin/capital config validate --json
.venv/bin/capital doctor --json
.venv/bin/capital db status --json
.venv/bin/capital corporate-actions status --project-root /home/user/HermesCapital --json
.venv/bin/capital corporate-actions demo --project-root /home/user/HermesCapital --json
uv run capital api status --json
uv run capital api routes
uv run capital api openapi --output docs/contracts/openapi/v1.json
uv run capital api demo --json
```

Quand `uv` est disponible dans le PATH, les mêmes commandes peuvent être préfixées par `uv run`; les résultats doivent être conservés avec la commande réellement exécutée. Aucun résultat Windows ne doit être déduit de la suite Linux.

## Validation M03 financière

```text
.venv/bin/pytest -q \
  backend/tests/unit/accounting \
  backend/tests/financial/accounting \
  backend/tests/integration/accounting \
  backend/tests/security/accounting \
  backend/tests/regression/accounting
.venv/bin/capital ledger demo --json
```

La matrice et la décision sont dans `docs/reports/M03_FINANCIAL_VERIFICATION.md` et le rapport final dans `docs/reports/M03_REPORT.md`. `capital ledger demo` crée une base temporaire synthétique puis la supprime ; il ne lance jamais le fonds officiel.

## Validation M04 broker

```text
.venv/bin/pytest -q backend/tests/financial/broker backend/tests/unit/orders
.venv/bin/pytest -q backend/tests/integration/test_cli_database.py
.venv/bin/capital broker demo --json
```

La démonstration M04 vérifie un ordre `BUY MARKET`, une session synthétique, un fill avec bid/ask et commission exacts, l'appel transactionnel à M03 et les deux réconciliations. Les tests dédiés couvrent `MARKET`/`LIMIT`, `BUY`/`SELL`, `DAY`/`GTC`/`GTD`, idempotence, liquidité partielle, annulation, expiration, reprise, concurrence, injection de panne, sessions et absence de look-ahead.

## Base et migrations

```text
.venv/bin/capital init --environment test
.venv/bin/capital db status --environment test --json
.venv/bin/capital ledger status --environment test --json
```

`0001_initial` et `0002_accounting` sont historiques et ne doivent pas être réécrites. `0003_broker` est la migration M04, `0004_valuation` la migration M05, `0005_corporate_actions` la migration M07.1 et `0006_api_security` la migration M08. La migration M08 ne s'applique jamais au démarrage : elle doit être lancée explicitement avant de provisionner un principal. M06 utilise une chaîne indépendante `market_0001_initial` pour `market.sqlite3`; elle ne passe pas par `capital.sqlite3` et sa réexécution est idempotente. Les validations utilisent des bases temporaires ; une migration appliquée n'est ni supprimée ni modifiée rétroactivement.

## Validation M05 valorisation

```text
.venv/bin/pytest -q backend/tests/unit/valuation backend/tests/financial/valuation backend/tests/integration/valuation
.venv/bin/capital valuation demo --scenario multi-asset --json
.venv/bin/capital valuation demo --scenario missing-data --json
.venv/bin/capital valuation demo --scenario fx-loss --json
```

Les scénarios M05 sont en mémoire ou sur bases temporaires; ils sont synthétiques et ne contactent aucun fournisseur. Le multi-actifs de référence doit observer NAV `10505 EUR`, valeur investie `8330 EUR`, résultat latent `530 EUR`, résultat économique `505 EUR` et rendement `0.0505`.

## Validation M06 marché

```text
.venv/bin/pytest -q backend/tests/unit/market_data backend/tests/integration/market_data
.venv/bin/pytest -q -s backend/tests/performance/test_market_performance.py
.venv/bin/ruff check backend/src backend/tests backend/migrations
.venv/bin/ruff format --check .
.venv/bin/mypy backend/src
.venv/bin/capital market db upgrade
.venv/bin/capital market status --json
.venv/bin/capital market providers --json
.venv/bin/capital market demo --json
.venv/bin/capital market reconcile --json
```

Le contrôle M06 attendu est offline. La démonstration traverse `Synthetic Provider → market.sqlite3 → sélection M06 → M05` et conserve NAV `10505 EUR`, résultat `505 EUR`, rendement `0.0505`. Les providers publics ont une sonde live séparée, non requise et non déclarée vérifiée ici.

## Validation M06.1 opérationnelle

M06.1 ajoute la dépendance déclarée et verrouillée `exchange-calendars>=4.13,<5` (résolue ici en `4.13.4`, avec ses dépendances Python 3.13). Elle est installée uniquement par `uv sync --locked` dans un environnement dédié; aucune installation globale ou correction manuelle de `uv.lock` n'est autorisée.

```text
uv lock --check
UV_PROJECT_ENVIRONMENT=/tmp/hermes-m061-clean uv sync --locked
.venv/bin/pytest -q
.venv/bin/ruff check backend/src backend/tests
.venv/bin/ruff format --check backend/src backend/tests
.venv/bin/mypy backend/src
.venv/bin/capital market demo --scenario stale-data --json
.venv/bin/capital market demo --scenario provider-correction --json
.venv/bin/capital market demo --scenario broker-integration --json
```

Le transport public reste désactivé sans `HC_ENABLE_NETWORK_PROVIDERS=true` et `market probe --confirm-network`. Les sondes live sont limitées à une requête, publiques et sans credential; elles ne sont jamais incluses dans la suite ordinaire. L'absence de sonde laisse les providers `LIVE_NOT_VERIFIED` et ne bloque pas les tests offline du transport/parser.


## Sauvegarde locale

```text
.venv/bin/capital ledger backup --target D:\HermesCapital\runtime\backups\capital.sqlite3
```

La commande utilise l'API SQLite et vérifie l'intégrité de la cible. Cette copie locale n'est pas une sauvegarde externe durable et ne prouve pas sa réception par le propriétaire.

## Échec ou dépendance indisponible

Un outil manquant doit être signalé. Il est interdit de remplacer silencieusement Python 3.13, d'utiliser l'environnement personnel du propriétaire, d'accéder au réseau ou de prétendre qu'une commande a réussi sans sortie observée. Aucun commit Git automatique, push ou dépôt distant n'est créé.
