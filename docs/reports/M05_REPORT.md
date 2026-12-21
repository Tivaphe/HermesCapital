# Rapport final M05 — Moteur de valorisation et NAV

## Décision

**`M05_COMPLETE_WITH_RESERVATIONS`**

M05 est clôturé dans la copie Linux/WSL `/home/user/HermesCapital`. Le moteur de valorisation, l'intégration M03 read-only, les snapshots/preuves M05, la migration, les contrats, la CLI et les tests demandés ont été implémentés et validés par des commandes réellement exécutées. Les réserves ne sont pas des échecs du calcul M05 : Windows natif, fournisseurs/calendriers live, cross-rates et extensions hors périmètre restent non prouvés ou différés.

M03 demeure `M03_COMPLETE_WITH_RESERVATIONS`, M04 demeure `M04_COMPLETE_WITH_RESERVATIONS`. M06 n'est pas commencé et reste interdit.

## Autorité et sécurité de frontière

- M03 reste l'autorité comptable unique pour capital, cash, réservations, quantités, coûts, frais, résultats réalisés et mouvements ;
- `M05 ValuationService` est indépendant de SQLAlchemy et ne possède aucune méthode de posting ;
- `M03AccountingSnapshotAdapter` utilise le replay et la réconciliation à une révision cohérente, en lecture seule ;
- M05 ne crée ni ledger, ni coût de revient, ni cash, ni position, ni gain, ni mouvement parallèle ;
- les ordres/exécutions M04 pending ne créent pas de détention et les réservations ne retirent pas la position valorisée ;
- les observations sont synthétiques, offline, déterministes et injectées ; aucun compte réel, provider live, donnée financière personnelle, Hermes Agent, Strata, service ou expérience officielle n'a été utilisé ;
- la liquidation est strictement hypothétique et ne réserve, ne soumet, n'exécute et ne modifie aucune donnée M03/M04.

## Implémentation livrée

### Domaine et calcul

- `backend/src/hermes_capital/domain/valuation/` : `ValuationQuery`, `ValuationPolicy`, `AccountingSnapshot`, `PortfolioSnapshot`, sélections prix/FX, résultats, issues, allocations et liquidation ;
- calculs en `Decimal` avec les helpers de précision M02 ;
- timestamps UTC injectés et séparation `valuation_as_of` / `knowledge_cutoff` / `generated_at` ;
- sélection déterministe close/last/mid/bid/reference avec fraîcheur par catégorie et provenance ;
- `QuoteUnit` conserve la normalisation GBX/GBP ; les quantités crypto fractionnelles restent exactes ;
- FX direct/inverse explicite, sans cross-rate ni parité implicite ;
- prix/FX future, indisponible, stale, listing incompatible, quote unit inconnue et ajustement inconnu produisent une issue ;
- donnée absente, devise absente, coût inconnu et NAV partielle restent `null`/qualifiés, jamais zéro silencieux ;
- cash settled/réservé/disponible, positions ouvertes/fermées, market value, carrying value, NAV, résultats, simple return, allocations et liquidation hypothétique.

### Intégration et persistance

- `M03AccountingSnapshotAdapter` : projection cash/réservations/quantités/coûts/résultats avec `upto_revision` ;
- `0004_valuation` suit `0003_broker` sans modifier l'historique ;
- `valuation_snapshots` et `valuation_evidence` sont insert-only ; les nombres financiers persistés sont du texte ;
- `ValuationSnapshotStore` rejoue exactement un même snapshot et refuse de l'écraser avec un JSON différent ;
- la preuve d'adaptateur vérifie les projections et le nombre de transactions avant/après lecture ;
- les preuves minimales prix/FX et le JSON complet du résultat sont conservés pour l'audit.

### CLI, contrats et documentation

- `capital valuation demo --scenario multi-asset|cash-only|missing-data|fx-loss --json` ;
- `capital valuation reconcile --fund-id ... --upto-revision ... --json` ;
- `docs/contracts/m05_valuation_query.schema.json`, `m05_valuation_result.schema.json`, fixtures et `M05_JSON_CONTRACTS.md` ;
- `fixtures/valuation/reference_multi_asset.json` ;
- `docs/CAPABILITY_MATRIX.md`, `docs/PORTFOLIO_VALUATION.md`, `docs/NET_ASSET_VALUE.md`, `docs/VALUATION_POLICY.md`, `docs/PRICE_SELECTION.md`, `docs/FX_VALUATION.md`, `docs/VALUATION_QUALITY.md`, `docs/PORTFOLIO_ALLOCATION.md`, `docs/ECONOMIC_RESULTS.md`, `docs/LIQUIDATION_ESTIMATE.md`, `docs/HISTORICAL_VALUATION.md`, `docs/VALUATION_RECONCILIATION.md`, `docs/progress/M05_PROGRESS.md` et ADR-018 ;
- `PROJECT_STATE.md`, `ROADMAP.md`, `README.md`, `BUILD.md`, `ARCHITECTURE.md`, `SECURITY.md`, `CHANGELOG.md` et le schéma global ont été actualisés ;
- version finale de développement appliquée après validation : `0.5.0-dev` / `0.5.0.dev0`.

## Portefeuille multi-actifs de référence

Fixture synthétique, sans prix réel :

| Élément | Valeur observée |
|---|---:|
| capital initial | `10000 EUR` |
| cash settled | `2175 EUR` |
| market value investie | `8330 EUR` |
| carrying value positions | `7800 EUR` |
| dépenses explicites | `25 EUR` |
| résultat latent brut | `530 EUR` |
| résultat économique net | `505 EUR` |
| NAV | `10505 EUR` |
| rendement simple | `0.0505` (`5.05 %`) |

La commission/dépense déjà comptabilisée reste incluse une seule fois dans le résultat économique; elle n'est pas déduite de nouveau de la NAV.

## Validation réellement observée

Toutes les commandes ci-dessous ont été exécutées dans le workspace après la migration et le bump de version :

| Contrôle | Résultat observé |
|---|---|
| `.venv/bin/pytest -q` | `202 passed in 5.51s` |
| tests M05 unit/financial/integration | `15 passed in 1.38s` |
| `.venv/bin/ruff check .` | `All checks passed!` |
| `.venv/bin/ruff format --check backend/src backend/tests backend/migrations` | `194 files already formatted` |
| `.venv/bin/ruff format --check .` | `285 files already formatted` |
| `.venv/bin/mypy backend/src` | `Success: no issues found in 103 source files` |
| `python -m compileall -q backend/src backend/tests backend/migrations` | `compileall-PASS` |
| migration fraîche | `current=head=0004_valuation`, `26` tables, `foreign_keys=1`, `integrity=ok` |
| runtime `capital db upgrade` | upgrade `0001` → `0004_valuation` réussi |
| `capital version --json` | `0.5.0.dev0` / `0.5.0-dev` |
| `capital config validate --json` | `VALID`, `development`, `paper` |
| `capital doctor --json` | `READY`, DB `0004_valuation`, WAL, foreign keys, integrity `ok` |
| `capital db status --json` | `0004_valuation`, integrity `ok` |
| `capital ledger status --json` | `READY` |
| `capital valuation demo multi-asset` | `COMPLETE`, NAV `10505 EUR`, return `0.0505` |
| `capital valuation demo missing-data` | `PARTIAL`, NAV `null`, issue `PRICE_MISSING` |
| `capital valuation demo fx-loss` | `COMPLETE`, NAV `9409.0909090909090909090909090909090909090909090909 EUR` |
| `capital ledger demo --json` | `PASS`, projection revision `5` |
| `capital broker demo --json` | `FILLED`, broker `PASS`, ledger `PASS` |
| `uv sync --locked` | non exécuté : `uv` absent du PATH et de `.venv/bin` |

Les tests de persistance couvrent migration, fermeture/réouverture, idempotence exacte et refus de modification d'un snapshot. Les tests read-only comparent la projection et le nombre de transactions avant/après l'adaptateur.

## Réserves et limites explicites

1. **Portabilité** : validation Linux/WSL seulement; Windows natif, PowerShell, verrouillage et permissions Windows restent `NOT_TESTED`.
2. **Données de marché** : aucun provider live, calendrier réel, cross-rate, corporate action ou traitement de suspension complet; les observations restent synthétiques.
3. **Historique** : le domaine représente une position fermée, mais la projection M03 utilisée par l'adaptateur expose principalement l'état courant; une restitution historique détaillée des positions closes est différée.
4. **Finance hors M05** : pas de moteur fiscal complet/after-tax, risque complet, attribution de performance complète, look-through ETF ou benchmark réel.
5. **Dépendance d'outillage** : `uv sync --locked` reste à exécuter dans un environnement disposant de `uv`; les validations réellement disponibles ont été faites avec `.venv/bin`.
6. **Préservation externe** : aucune publication, dépôt distant, push, commit automatique, archive de livraison ou sauvegarde externe n'a été réalisé.

Ces réserves sont conformes au périmètre autorisé et n'autorisent pas M06.

## Arrêt

Le jalon M05 est clos avec réserves. `docs/reports/M05_REPORT.md` est le dernier livrable de décision. Aucun travail M06 ne doit commencer dans cette conversation.
