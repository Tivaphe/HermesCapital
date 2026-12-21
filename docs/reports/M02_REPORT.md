# Rapport M02 — Financial Domain Modeling

## Statut final

**`M02_COMPLETE_WITH_RESERVATIONS`**

M02 est implémenté dans `/home/user/HermesCapital`, testé hors ligne et validé par la suite Python, Ruff, mypy, la CLI et les contrôles SQLite en lecture seule. Les réserves correspondent au périmètre explicitement exclu et aux scripts PowerShell qui ne peuvent pas être exécutés dans l'environnement Linux de l'agent.

Aucun accès réseau, fournisseur de données, compte réel, broker, wallet, credential, fonds officiel ou commit Git n'a été utilisé ou créé.

## 1. Objectif et frontières

M02 fournit un modèle métier financier pur, testable en mémoire, sans dépendance à SQLite, SQLAlchemy, Alembic, FastAPI, YAML, variables d'environnement, fournisseurs de données, Hermes, Strata, LLM ou heure système implicite.

Le domaine ne persiste rien et ne charge pas de configuration. L'adaptateur hors domaine `backend/src/hermes_capital/services/domain_configuration.py` reçoit une configuration M01 déjà validée et produit un graphe `DRAFT` en mémoire.

Restent volontairement hors périmètre : ledger et double-entry comptable, broker, exécution, valorisation complète, fiscalité opérationnelle, données réelles, API, dashboard, MCP, Hermes, Strata, cron, services Windows, apprentissage, recherche réseau et démarrage du fonds officiel.

## 2. Modèle livré

### Primitives et précision

- identifiants métier préfixés et vérifiés sur UUID ;
- `Decimal` pour montants, prix, quantités, frais, taux et ratios ;
- refus des `float`, booléens numériques, NaN et infinis ;
- contexte Decimal local, sans mutation du contexte global ;
- politiques d'arrondi explicites ;
- `Money`, `Quantity`, `Percentage`, `Rate` et `BasisPoints` ;
- opérations monétaires limitées aux devises compatibles ;
- contrats de sérialisation conservant les valeurs Decimal sous forme textuelle.

### Devises et change

- `Currency` et `CurrencyRegistry` pour les devises ISO explicitement enregistrées ;
- distinction entre devise ISO, cryptoactif et unité de cotation ;
- `ExchangeRate` orienté, strictement positif et associé à une `Provenance` ;
- séparation entre timestamp d'observation et fenêtre de disponibilité ;
- dates métier timezone-aware et normalisées UTC.

### Instruments, listings et marché

- `FinancialInstrument` et identifiants externes distincts ;
- classifications, statut de cycle de vie, métadonnées cryptoactif et produit inverse ;
- `TradingVenue`, `InstrumentListing`, symboles et `QuoteUnit` séparés ;
- contraintes de pas de cotation et de quantité ;
- `Price`/observation de marché avec qualité, provenance, timestamp et disponibilité ;
- `Eligibility` tri-valuée : `ELIGIBLE`, `INELIGIBLE`, `UNKNOWN`, sans autorisation implicite.

### Portefeuille, fonds et expériences

- comptes simulés `PAPER`, soldes cash multidevise et réservations ;
- positions et snapshots immuables ;
- quantités détenues, réservées et soldes non négatifs ;
- quantité réservée jamais supérieure à la quantité détenue ;
- expériences distinctes des fonds ;
- fonds uniquement `PAPER`, statuts et transitions explicites ;
- aucune sélection implicite de l'expérience `experiment` ;
- statut initial du graphe issu de M01 : `DRAFT`.

### Mandats et politiques

- mandats immuables et versionnés ;
- univers d'investissement et restrictions V1 ;
- politiques de risque, ESG/sustainability et coûts ;
- hypothèses de frais/slippage représentées comme paramètres Decimal ;
- références fiscales non validées et séparées d'une fiscalité opérationnelle ;
- historique préservé par création de nouvelles versions, sans mutation rétroactive.

## 3. Fixtures et contrats

Les fichiers suivants sont synthétiques, déterministes et hors ligne :

- `fixtures/domain/currencies.json` : EUR, USD, GBP, JPY et KWD ;
- `fixtures/instruments/synthetic_instruments.json` : actions, ETF, cryptoactif, cotation en pence, produit inverse et statuts historiques ;
- `fixtures/portfolio/synthetic_portfolio.json` : fonds PAPER, cash multidevise et positions ;
- `fixtures/contracts/` : Money, ExchangeRate, FinancialInstrument, InstrumentListing, Position, Fund et InvestmentMandate.

Les 10 fichiers JSON ont été chargés avec succès après leur création. Aucune fixture n'écrit dans un runtime officiel.

## 4. Documentation et décisions

La documentation M02 comprend notamment :

- `docs/FINANCIAL_DOMAIN.md` ;
- `docs/FINANCIAL_PRECISION.md` ;
- `docs/INSTRUMENT_MODEL.md` ;
- `docs/INVESTMENT_MANDATE.md` ;
- `docs/FINANCIAL_SCENARIOS.md` ;
- `docs/DATA_CONTRACTS.md` ;
- diagrammes Mermaid dans la documentation métier ;
- `docs/decisions/ADR-007-decimal-precision.md` à `ADR-012-provenance-availability.md` ;
- `docs/DATABASE_SCHEMA.md` avec la stratégie SQLite future, sans migration financière en M02 ;
- `docs/milestones/M02-domain.md`.

## 5. Validation réellement exécutée

Les commandes ont été exécutées dans le dépôt avec Python 3.13 et l'environnement uv du projet. Résultats finaux après correction de l'adaptateur :

| Contrôle | Résultat |
|---|---|
| `uv run pytest -q` | **136 passed** |
| `uv run ruff check .` | **All checks passed** |
| `uv run ruff format --check .` | **187 files already formatted** après formatage de l'adaptateur |
| `uv run mypy backend/src` | **Success: no issues found in 60 source files** |
| `capital version --json` | réussi, version `0.1.0.dev0` / affichage `0.1.0-dev` |
| `capital config validate` | `VALID`, `development`, `paper` |
| `capital config show --json` | configuration publique résolue, sans secret |
| `capital db status --json` | WAL, foreign keys, intégrité `ok`, `0001_initial` à jour |
| `capital doctor --json` | `READY`, réseau et agent désactivés |
| chargement JSON des fixtures/contrats | 10 fichiers valides |

Les contrôles DB et la commande `doctor` ont inspecté le runtime existant en lecture seule. `capital init` et `capital db upgrade` n'ont pas été relancés dans cette validation afin de ne pas modifier inutilement le runtime. Les scripts PowerShell n'ont pas été exécutés sous Linux.

## 6. Tests ajoutés ou conservés

La suite conserve les tests M00/M01 et ajoute des tests unitaires et financiers sur :

- précision et arrondis ;
- devises, incompatibilités et registre ;
- taux de change et temporalité ;
- identifiants, instruments, classifications et listings ;
- qualité des observations et éligibilité ;
- comptes, positions et réservations ;
- statuts de fonds et expériences ;
- mandats, politiques, versions et inconnues ;
- sérialisation sans perte de précision ;
- absence d'importations d'infrastructure depuis le domaine ;
- scénarios synthétiques déterministes ;
- adaptation de la configuration M01 vers un graphe draft.

## 7. Réserves et décision de clôture

Les réserves ne sont pas des erreurs de M02 : elles matérialisent les frontières acceptées. En particulier, le modèle ne prétend pas calculer un portefeuille valorisé, ne journalise pas d'écritures comptables, ne simule pas d'exécution et ne lit aucune donnée de marché réelle.

Le statut final est donc **`M02_COMPLETE_WITH_RESERVATIONS`**. `PROJECT_STATE.md`, `CHANGELOG.md`, `ROADMAP.md` et la documentation pertinente ont été mis à jour.

**M03 n'est pas commencé. Le travail s'arrête ici jusqu'à une nouvelle autorisation explicite.**
