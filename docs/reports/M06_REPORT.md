# Rapport final M06 — Market Data Providers and Financial Data Pipeline

## Décision

**`M06_COMPLETE_WITH_RESERVATIONS`**

Le jalon M06 a été implémenté et validé dans la copie Linux/WSL `/home/user/HermesCapital`. Le résultat couvre le pipeline offline-first, la base marché indépendante, les fournisseurs interchangeables, la provenance, la qualité, la temporalité, les sessions, les révisions, le cache, la sélection sans look-ahead, l'adaptateur M05 et la qualification contrôlée M04.

La décision n'est pas `M06_COMPLETE` car aucun provider live ni calendrier officiel n'a été vérifié dans cette session, Windows natif n'a pas été exécuté, et les extensions de corporate actions/cross-rates restent hors périmètre. Aucun de ces éléments ne constitue une autorisation M07.

```text
READY FOR M07: NO
M07 STARTED: NO
OFFICIAL EXPERIMENT: NOT STARTED
REAL TRADING: DISABLED
```

## Autorité et frontières

- **M03** reste l'autorité unique de capital, cash, positions, coûts, écritures et résultats comptables;
- **M04** reste l'autorité des ordres et exécutions `PAPER`;
- **M05** reste l'autorité de valorisation et NAV;
- **M06** est seulement l'autorité des observations externes, de leur provenance, qualité, temporalité et sélection;
- M06 ne crée ni capital, solde, position, ordre, exécution, coût historique, transaction M03 ou modification M05;
- les tests et démonstrations utilisent des bases temporaires ou la base marché explicitement migrée; aucun compte, wallet, credential, abonnement, clé API ou service permanent n'a été créé.

## Fonctionnalités livrées

### Domaine canonique immutable

`backend/src/hermes_capital/domain/market_data/models.py` ajoute des dataclasses frozen et typées pour:

- `MarketObservation`/`PriceObservation`;
- `QuoteObservation` avec `bid <= ask`;
- `TradeObservation`;
- `OHLCVBar` avec bornes OHLC, volume non négatif, granularité et `is_complete`;
- `FXRateObservation` avec paire orientée et absence de parité implicite;
- `MarketDataProvenance` avec `market_event_at`, `available_at`, `received_at`, `ingested_at`, source et hash;
- `MarketDataQuality` avec validation, fraîcheur, session et quatre scopes display/research/valuation/execution;
- `MarketDataIssue`, erreurs structurées, `MarketDataSelection`, `MarketDataRequest`, `RefreshPlan`, `ProviderHealth`;
- identités `InstrumentIdentity`, `InstrumentListingIdentity`, `ProviderInstrumentMapping`;
- `MarketSession`/`TradingCalendar`, `AS_KNOWN` et `ECONOMIC_RECONSTRUCTION`.

Les nombres de marché sont `Decimal`; les contrats JSON représentent les nombres en chaînes. Les objets ne mutent pas après construction et les collections internes sont des tuples.

### Providers

Le contrat `MarketDataProviderProtocol` est interchangeable et injecté par `ProviderRegistry`.

| Provider | Statut observé | Frontière |
|---|---|---|
| `synthetic.m06` | `IMPLEMENTED_OFFLINE_VERIFIED` | déterministe, aucun réseau, fixtures et démo |
| `yahoo.finance` | `LIVE_NOT_VERIFIED` | interface publique actions/ETF déclarée; transport live non vérifié |
| `kraken.public` | `LIVE_NOT_VERIFIED` | endpoints publics crypto uniquement; aucune route privée |
| `ecb.reference.fx` | `LIVE_NOT_VERIFIED` | référence FX EOD, pas un prix d'exécution |
| `frankfurter.reference.fx` | `LIVE_NOT_VERIFIED` | référence FX secondaire, pas de parité stablecoin |

Les adaptateurs publics refusent par défaut avec `NETWORK_DISABLED`. Le verrou global `HC_ENABLE_NETWORK_PROVIDERS=false` est préservé; aucune sonde live n'a été comptée comme preuve.

### Base, migrations et cache

- chemin runtime: `runtime/<environment>/databases/market.sqlite3`;
- base capital inchangée: `capital.sqlite3` reste sur `0004_valuation`;
- chaîne indépendante: `market_0001_initial`, implémentée par `infrastructure/market_database/migrations.py`;
- tables: providers, instruments, listings, mappings, observations, current revisions, revisions, issues, sessions, acquisitions et cache;
- SQLite WAL, foreign keys et `integrity_check`;
- réponse identique: `IDEMPOTENT`;
- correction: nouvelle révision insert-only, ancienne valeur conservée;
- `MarketCache`: hash SHA-256, expiration explicite, mode cache-only possible;
- fonctions `plan_refresh`, `refresh_due`, `refresh_instrument`, `refresh_portfolio`, `backfill_history` et `refresh --dry-run`; aucun scheduler ou worker permanent.

La dernière vérification de migration fraîche et réexécutée deux fois a produit:

```text
current_revision: market_0001_initial
head_revision:    market_0001_initial
table_count:      12
journal_mode:     wal
foreign_keys:     true
integrity:        ok
```

### Normalisation, qualité et look-ahead

Le service `MarketDataService`:

- refuse une observation future à l'ingestion et la met en quarantaine;
- refuse une disponibilité inconnue en mode `AS_KNOWN`;
- distingue événement de marché, disponibilité, réception et ingestion;
- refuse/qualifie `STALE_RESPONSE`, `LOOK_AHEAD`, `OBSERVATION_AMBIGUOUS`, `CURRENCY_PAIR_MISMATCH`, `CALENDAR_UNKNOWN` et autres issues;
- refuse les cross-rates implicites et ne traite pas un stablecoin comme USD;
- ne rend pas une barre incomplète éligible à la valorisation;
- permet une reconstruction `ECONOMIC_RECONSTRUCTION` explicitement séparée de l'information passée;
- distingue une donnée montrable, cherchable, valorisable et qualifiable pour exécution.

Le cas temporel 16:05 événement / 16:20 publication / 16:21 réception / 16:21:02 ingestion est représentable et ne devient admissible à `AS_KNOWN` qu'après la cutoff de disponibilité.

### Calendriers

`providers/calendars/local.py` fournit un fallback déterministe:

- XPAR/XAMS en fuseau `Europe/Paris`;
- XNYS/XNAS en fuseau `America/New_York`;
- crypto en continu UTC;
- week-ends et quelques jours fériés injectés;
- séances raccourcies/breaks représentables dans le modèle;
- DST géré par `zoneinfo`.

Il s'agit d'une qualification locale, pas d'une preuve du statut officiel de la place ou de l'absence de suspension.

### Intégrations M05 et M04

`M05MarketDataAdapter` convertit une sélection M06 admissible en `Price` ou `FxObservation` M05. Il n'importe aucun transport et ne fait aucun appel réseau. Le chemin démonstratif est:

```text
Synthetic Provider
  -> normalize/quality/temporal selection M06
  -> market.sqlite3 temporaire
  -> M05MarketDataAdapter
  -> ValuationService M05
```

`qualify_for_m04` renvoie une qualification contrôlée (`ELIGIBLE`/`REJECTED`) avec motifs, mais ne soumet aucun ordre et ne modifie pas le broker.

## Référence financière obligatoire

`capital market demo --json` a réellement observé:

```json
{
  "m05": {
    "status": "COMPLETE",
    "nav": {"amount": "10505", "currency": "EUR"},
    "economic_result": {"amount": "505", "currency": "EUR"},
    "simple_return": "0.0505"
  },
  "invariants": {
    "capital_database_written": false,
    "m03_mutated": false,
    "m04_mutated": false,
    "network_called": false
  }
}
```

Le scénario missing-data M05 reste `PARTIAL`, NAV `null`, return `null`, issue `PRICE_MISSING`. Aucun zéro implicite n'est utilisé.

## CLI livrée

```text
capital market status --json
capital market providers --json
capital market capabilities --provider synthetic.m06 --json
capital market health --json
capital market mappings --json
capital market quality --json
capital market issues --json
capital market quote --listing-id LISTING-1 --acquire --json
capital market history --listing-id LISTING-1 --json
capital market fx --base EUR --quote USD --json
capital market calendar --venue XPAR --json
capital market refresh --listing-id LISTING-1 --dry-run --json
capital market reconcile --json
capital market db status --json
capital market db upgrade
capital market demo --json
```

Aucune acquisition réseau n'est implicite. `--acquire` choisit explicitement un provider; le provider synthétique reste offline.

## Tests et contrôles réellement exécutés

| Contrôle | Résultat |
|---|---|
| suite complète `pytest -q` | `220 passed in 5.82s` |
| tests M06 unit/integration | `17 passed in 0.51s` lors du contrôle ciblé final |
| performance `test_market_performance.py` | `1 passed in 0.87s` |
| Ruff check `.` | `All checks passed!` |
| Ruff format `--check .` | `324 files already formatted` |
| mypy `backend/src` | `Success: no issues found in 129 source files` |
| compileall source/tests/migrations | `compileall=0` |
| schémas JSON M06 | `schemas_json_ok=4` |
| version CLI | `0.6.0.dev0` / `0.6.0-dev` |
| config/doctor | `VALID` / `READY`; capital `0004_valuation`, WAL, foreign keys, integrity `ok` |
| M05 multi-asset | `COMPLETE`, NAV `10505`, result `505`, return `0.0505` |
| M05 missing-data | `PARTIAL`, NAV `null`, issue `PRICE_MISSING` |
| market status/health | market `READY`; synthetic `READY`; publics `DISABLED/NETWORK_DISABLED` |
| market reconcile | `PASS`, `market_0001_initial`, 12 tables, integrity `ok` |
| migration market fraîche + seconde upgrade | idempotence PASS, foreign keys true, integrity `ok` |
| live probes | aucune exécutée; statut `LIVE_NOT_VERIFIED` |
| `uv sync --locked` | non exécuté; `uv` absent du PATH et de `.venv/bin` |

Mesure performance synthétique finale, format `(instruments, ingestion_seconds, selection_seconds, selected)`:

```text
M06_PERFORMANCE [
  (10, 0.008406446999288164, 0.00666398700013815, 10),
  (50, 0.03524455099977786, 0.036450010999942606, 50),
  (100, 0.06166385899996385, 0.04303270600030373, 100),
  (500, 0.2658665809995, 0.2225029520004682, 500),
]
```

Ces durées sont des mesures locales avec SQLite et fixtures synthétiques; elles ne sont pas des SLO ni un benchmark de marché réel. Le test valide 10/50/100/500 sélections. Les longues histoires multi-séances, N+1 SQL exhaustif, mémoire de production et profils distribués restent réservés.

## Fichiers M06 principaux

- `docs/milestones/M06-market-data.md`;
- `docs/progress/M06_PROGRESS.md`;
- `docs/M06_MARKET_DATA.md`;
- `docs/contracts/M06_JSON_CONTRACTS.md` et les schémas `m06_market_observation.schema.json`, `m06_selection.schema.json`, `m06_provider.schema.json`, `m06_reconciliation.schema.json`;
- `backend/src/hermes_capital/domain/market_data/`;
- `backend/src/hermes_capital/providers/`;
- `backend/src/hermes_capital/services/market_data/`;
- `backend/src/hermes_capital/infrastructure/market_database/`;
- `backend/src/hermes_capital/infrastructure/market_repositories/`;
- `backend/src/hermes_capital/infrastructure/market_cache/`;
- `backend/tests/unit/market_data/`, `backend/tests/integration/market_data/`, `backend/tests/performance/`;
- `backend/tests/fixtures/m06/multi_asset_observations.json`;
- `backend/market_migrations/`.

## Réserves explicites

1. **Providers live** : aucun appel live n'a été réalisé; les quatre adaptateurs publics restent non vérifiés.
2. **Calendriers** : le fallback local ne prouve pas les suspensions, fermetures exceptionnelles, microstructure ou calendriers officiels.
3. **Corporate actions** : détectées/qualifiables seulement; aucune comptabilisation M03/M05.
4. **Cross-rates** : volontairement refusés; seuls taux FX directs/inverses avec preuve temporelle sont admissibles.
5. **Portabilité** : Linux/WSL observé; Windows natif et PowerShell `NOT_TESTED`.
6. **Outillage** : `uv` absent; le lock n'a pas été résolu ni régénéré; seule la métadonnée de version du package a été alignée manuellement comme lors du jalon précédent.
7. **Préservation externe** : aucun commit, push, dépôt distant, publication ou sauvegarde externe n'a été effectué.

## Arrêt

M06 est clôturé sous `M06_COMPLETE_WITH_RESERVATIONS`. Après ce rapport et la mise à jour finale de `PROJECT_STATE.md`, l'agent s'arrête. M07 n'est pas commencé et ne doit pas commencer.
