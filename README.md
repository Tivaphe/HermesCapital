![Hermes Capital — Globe financier IA](Hermes%20Capital%20_%20Globe%20financier%20IA.png)

# ◈ Hermes Capital

**Laboratoire local d'expérimentation d'investissement fictif**

Hermes Capital étudie des modèles financiers synthétiques, leur comptabilité et leur audit. Il ne se connecte jamais à un courtier réel, n'utilise pas d'identifiants de trading, ne transfère pas de fonds et n'accède pas au patrimoine du propriétaire.

## Statut réel

- **Copie de travail :** `/home/user/HermesCapital`
- **Cible Windows distincte :** `D:\HermesCapital` — non validée ici
- **M03 :** `M03_COMPLETE_WITH_RESERVATIONS`
- **M04 :** `M04_COMPLETE_WITH_RESERVATIONS`
- **Version actuelle :** `0.8.0-dev` (`0.8.0.dev0`)
- **M05 :** `M05_COMPLETE_WITH_RESERVATIONS`
- **M06 :** `M06_COMPLETE_WITH_RESERVATIONS`
- **M07.1 :** `COMPLETE_WITH_RESERVATIONS` — final Phase I financial acceptance PASS on synthetic/offline scope, M03 remains authority
- **M08 :** `AUTHORIZED / IMPLEMENTED_WITH_RESERVATIONS` — API HTTP locale, bearer local, scopes, OpenAPI, CLI et tests HTTP
- **M09 :** `AUTHORIZED / IN_PROGRESS` — dashboard initial en français, synthétique/PAPER et lecture seule
- **Mode :** opérations synthétiques, offline-first, `PAPER`, settlement EUR V1

M00, M01, M02, la décision M03 et les rapports M04–M06.1 sont conservés. M04 est terminé avec réserves pour la plateforme et la préservation externe. M05 est clôturé sous `M05_COMPLETE_WITH_RESERVATIONS`; M06 est clôturé sous `M06_COMPLETE_WITH_RESERVATIONS` avec réserves explicites; M07.1 est clôturé sous `COMPLETE_WITH_RESERVATIONS` pour son périmètre synthétique/offline.

## Dashboard M09 en cours

Le dashboard React/TypeScript fournit une vue d'ensemble, portefeuille, transactions, allocation, performance, configuration du fonds et santé des services. Par défaut il affiche un jeu de démonstration explicitement fictif. La connexion à l'API M08 est optionnelle et en lecture seule ; aucun ordre ne peut être envoyé depuis cette première interface.

```bash
cd frontend
npm ci
npm run dev
```

L'API locale doit être démarrée séparément et le principal provisionné explicitement pour quitter le mode démo. Voir [`docs/milestones/M09-frontend-initial.md`](docs/milestones/M09-frontend-initial.md) et [`frontend/README.md`](frontend/README.md).

## Ce que M03 fournit

- plan de comptes typé, journal équilibré et texte SQLite exact ;
- capital synthétique autorisé, idempotence, atomicité et concurrence ;
- cash, quantités, réservations, acquisitions, dispositions, commissions ;
- coût weighted-average, crypto synthétique et conversions FX explicites ;
- reversals compensatoires, replay, trial balance, réconciliation et backup local ;
- démonstration isolée sans fonds officiel.

## Ce que M04 fournit

- broker interne `PAPER` offline et données `synthetic.*` ;
- `MARKET`/`LIMIT`, `BUY`/`SELL`, `DAY`/`GTC`/`GTD` ;
- réservations M03, fills partiels, annulation, expiration, idempotence persistante et reprise ;
- sessions synthétiques, bid/ask, spread, slippage, commissions exactes et absence de look-ahead ;
- intégration atomique au ledger M03, migration `0003_broker`, réconciliation et CLI `capital broker demo` ;
- contrats JSON versionnés et documentation Mermaid.

Le broker n'a aucun solde, coût de revient, journal ou mouvement SQL parallèle. Aucun LLM ne fixe un prix, ne poste une écriture ou ne modifie l'historique.

## Ce que M05 fournit

- domaine de valorisation immutable et indépendant de SQLAlchemy ;
- snapshot M03 read-only à révision cohérente, cash settled/réservé/disponible et positions ;
- NAV déterministe en `Decimal`, prix `QuoteUnit` (dont GBX), crypto fractionnelle, FX direct/inverse ;
- qualité/fraîcheur, `AS_KNOWN`, données manquantes explicites, résultats, allocations et liquidation hypothétique ;
- migration `0004_valuation`, snapshots et preuves minimales insert-only ;
- CLI `capital valuation demo` avec scénarios synthétiques et contrats JSON M05.

M05 ne télécharge aucune donnée live et ne crée ni ledger, ni coût, ni position parallèle. M07.1 traite séparément les droits et opérations sur titres; M05 reste read-only depuis M07. Les cross-rates non documentés, fiscalité after-tax, risque complet, API, frontend, Hermes et Strata restent hors périmètre.

## Ce que M06 fournit

- domaine canonique immutable `domain/market_data` pour observations, quotes, barres, FX, provenance, temporalité, qualité et sessions ;
- identités instrument/listing et mappings fournisseurs versionnés, indépendants d'un ticker seul ;
- Protocols de fournisseurs interchangeables avec provider synthétique offline vérifié et adaptateurs publics live explicitement `LIVE_NOT_VERIFIED` ;
- `market.sqlite3` et migration indépendante `market_0001_initial`, révisions insert-only, cache local, refresh déterministe et reprise cache-only ;
- contrôles Decimal de normalisation, qualité, sessions, stale, future, ambiguïté, disponibilité et look-ahead (`AS_KNOWN`/`ECONOMIC_RECONSTRUCTION`) ;
- CLI `capital market ...`, contrats JSON M06, fixtures et tests offline ;
- adaptateur read-only vers M05 sans appel réseau dans la valorisation et qualification contrôlée pour M04.

Le réseau reste verrouillé par `HC_ENABLE_NETWORK_PROVIDERS=false`. Yahoo Finance, Kraken public, BCE et Frankfurter sont des adaptateurs déclarés mais non live vérifiés. Les observations M06 ne créent jamais capital, solde, position, ordre, exécution, coût historique ou transaction M03.

## Ce que M07.1 fournit

- modèle immutable de corporate actions, révisions, annulations, provenance et hash de payload;
- droits historiques sur positions M03 rejouées, accrual de dividendes/distributions, retenue explicite et paiement idempotent;
- FX explicite et temporel pour les montants non-EUR, sans conversion implicite;
- splits/reverse splits exacts, conservation du coût historique et cash-in-lieu seulement sur prix déclaré;
- revue obligatoire pour retenue inconnue, fraction ambiguë, actions complexes, crypto et données insuffisantes;
- migration `0005_corporate_actions`, transaction partagée M03/M07, réconciliation et CLI `capital corporate-actions`;
- fixtures et démonstrations synthétiques/offline uniquement — aucun provider, broker réel, compte ou fonds n'est utilisé.

La mise en œuvre M07.1 n'autorise ni trading réel, ni expérience officielle, ni worker permanent. M03 reste l'autorité comptable, M06 reste read-only depuis M07 et M05 n'est pas muté.

## Installation et validation

La procédure Windows ci-dessous est documentaire et `NOT_TESTED` dans le sandbox Linux :

```powershell
Set-Location D:\HermesCapital
uv venv --python 3.13
uv sync
uv run pytest -q
```

Validation locale observée :

```text
.venv/bin/pytest -q
.venv/bin/ruff check backend/src backend/tests backend/migrations
.venv/bin/ruff format --check backend/src backend/tests backend/migrations
.venv/bin/mypy backend/src
.venv/bin/capital ledger demo --json
.venv/bin/capital broker demo --json
.venv/bin/capital market db upgrade
.venv/bin/capital market status --json
.venv/bin/capital market demo --json
.venv/bin/capital corporate-actions status --project-root /home/user/HermesCapital --json
.venv/bin/capital corporate-actions demo --project-root /home/user/HermesCapital --json
```

Aucun réseau financier, compte réel, credential, dépôt distant, push, commit automatique ou licence n'est créé.

## Documentation principale

- [`PROJECT_STATE.md`](PROJECT_STATE.md) — état et décisions réellement vérifiés ;
- [`AGENTS.md`](AGENTS.md) — règles d'agent ;
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — frontières M03/M04 ;
- [`BUILD.md`](BUILD.md) — installation et validations ;
- [`docs/reports/M03_FINANCIAL_VERIFICATION.md`](docs/reports/M03_FINANCIAL_VERIFICATION.md) — matrice financière ;
- [`docs/reports/M03_REPORT.md`](docs/reports/M03_REPORT.md) — rapport final M03 ;
- [`docs/milestones/M04-broker.md`](docs/milestones/M04-broker.md) — contrat M04 ;
- [`docs/M04_BROKER.md`](docs/M04_BROKER.md) — architecture Mermaid et reprise ;
- [`docs/contracts/M04_JSON_CONTRACTS.md`](docs/contracts/M04_JSON_CONTRACTS.md) — contrats JSON M04 ;
- [`docs/contracts/M05_JSON_CONTRACTS.md`](docs/contracts/M05_JSON_CONTRACTS.md) — contrats JSON M05 ;
- [`docs/contracts/M06_JSON_CONTRACTS.md`](docs/contracts/M06_JSON_CONTRACTS.md) — contrats JSON M06 ;
- [`docs/architecture/m07_corporate_actions.md`](docs/architecture/m07_corporate_actions.md) — architecture M07.1 ;
- [`docs/milestones/M07.1-corporate-actions.md`](docs/milestones/M07.1-corporate-actions.md) — critères M07.1 ;
- [`docs/reports/M07.1_PROGRESS.md`](docs/reports/M07.1_PROGRESS.md) — progression et réserves M07.1 ;
- [`docs/milestones/M08_API_HTTP.md`](docs/milestones/M08_API_HTTP.md) — API HTTP locale, sécurité, routes et limites ;
- [`docs/reports/M08_API_VALIDATION.md`](docs/reports/M08_API_VALIDATION.md) — validation HTTP M08 ;
- [`docs/contracts/openapi/v1.json`](docs/contracts/openapi/v1.json) — contrat OpenAPI reproductible ;
- [`docs/reports/M07.1_FINAL_VERIFICATION.md`](docs/reports/M07.1_FINAL_VERIFICATION.md) — vérification finale de l'implémentation M07.1 ;
- [`docs/reports/PHASE_1_FINANCIAL_ACCEPTANCE.md`](docs/reports/PHASE_1_FINANCIAL_ACCEPTANCE.md) — sortie financière de Phase I ;
- [`docs/progress/M07.1_FINAL_ACCEPTANCE_PROGRESS.md`](docs/progress/M07.1_FINAL_ACCEPTANCE_PROGRESS.md) — progression de l'acceptance finale ;
- [`docs/PHASE_1_CAPABILITIES.md`](docs/PHASE_1_CAPABILITIES.md) — matrice de capacités de sortie ;
- [`backend/tests/integration/financial/test_phase1_financial_acceptance.py`](backend/tests/integration/financial/test_phase1_financial_acceptance.py) — preuve financière transversale ;
- [`backend/tests/integration/financial/test_m07_financial_e2e.py`](backend/tests/integration/financial/test_m07_financial_e2e.py) — preuve financière M07.1 ;
- [`docs/M06_MARKET_DATA.md`](docs/M06_MARKET_DATA.md) — usage et frontières M06 ;
- [`docs/CAPABILITY_MATRIX.md`](docs/CAPABILITY_MATRIX.md) — capacités et limites observées ;
- [`docs/reports/M05_REPORT.md`](docs/reports/M05_REPORT.md) — rapport final M05 ;
- [`docs/reports/M06_REPORT.md`](docs/reports/M06_REPORT.md) — rapport final M06 conservé ;
- [`docs/milestones/M06.1-operational-readiness.md`](docs/milestones/M06.1-operational-readiness.md) — périmètre et décision M06.1 ;
- [`docs/progress/M06.1_PROGRESS.md`](docs/progress/M06.1_PROGRESS.md) — progression et contrôles réellement exécutés ;
- [`docs/reports/M06.1_REPORT.md`](docs/reports/M06.1_REPORT.md) — rapport opérationnel M06.1 ;
- [`docs/reports/M06.1_REQUIREMENTS_MATRIX.md`](docs/reports/M06.1_REQUIREMENTS_MATRIX.md) — matrice d'exigences et preuves ;
- [`docs/PORTABILITY.md`](docs/PORTABILITY.md) — séparation développement/déploiement ;
- [`docs/GITHUB_MIGRATION.md`](docs/GITHUB_MIGRATION.md) — publication future sans action distante.
