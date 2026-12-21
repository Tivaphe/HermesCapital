# Architecture

## Décision générale

Hermes Capital est un **monolithe modulaire local-first**. Les processus sont séparés uniquement lorsqu'une séparation apporte une protection, une indépendance opérationnelle ou une responsabilité claire. Le projet suit les principes de Clean Architecture sans multiplier les microservices.

```text
                 CLIENTS
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
    Dashboard Web        Hermes Agent
          │                   │
          ▼                   ▼
    Observer API          MCP Server
          │                   │
          └─────────┬─────────┘
                    ▼
          Application services
                    │
                    ▼
              Domain layer
                    │
                    ▼
          Infrastructure adapters
        ┌───────────┼───────────┐
        ▼           ▼           ▼
     SQLite      Providers    Storage
```

## Couches

### Domain

Règles indépendantes : instruments, monnaies, positions, ordres, comptabilité, frais, fiscalité, performance et risque. Cette couche ne doit dépendre d'aucun transport HTTP, modèle IA, fournisseur de données ou framework d'interface.

### Application services

Cas d'usage : soumettre un ordre, exécuter une transaction fictive, valoriser, calculer une exposition, enregistrer une recherche, versionner une stratégie, planifier une session et vérifier un budget de calcul.

### Infrastructure

SQLite WAL, fichiers, Parquet si nécessaire, fournisseurs de marché, RSS, Strata, Hermes, MCP, sauvegardes et journalisation.

### Présentation

API locale et dashboard. Aucun calcul comptable déterminant ne doit exister exclusivement dans le navigateur.

## Processus cibles

| Processus | Responsabilité | Port |
|---|---|---:|
| `capital-core` | domaine financier, REST local M08 ; MCP non activé | 8766 |
| `capital-observer` | dashboard et évaluations privées | 8765 |
| `capital-worker` | collecte, valorisation et alertes déterministes | aucun |
| `capital-inference-gateway` | arbitrage LLM facultatif | 8767 |

Le worker ne remplace pas les sessions Hermes. Il traite uniquement les opérations déterministes ne nécessitant aucune inférence.

## Bases et données

```text
runtime/databases/
├── capital.sqlite3
├── market.sqlite3
├── research.sqlite3
└── telemetry.sqlite3

runtime/observer_private/
├── observer.sqlite3
├── benchmarks.sqlite3
├── experiments.sqlite3
└── evaluations/
```

- `capital` : fonds, cash, positions, transactions et écritures ;
- `market` : cotations, historiques, devises et événements ;
- `research` : recherches, thèses, notes et apprentissage ;
- `telemetry` : sessions, erreurs et métriques d'utilisation ;
- `observer` : données privées du propriétaire ;
- `benchmarks` et `experiments` : évaluation indépendante.

Les mutations atomiques restent dans une même transaction de la base comptable. Les données de marché utilisées pour exécuter un ordre sont copiées avec leur provenance dans l'historique de l'ordre.

## Frontières de confiance

L'agent est un demandeur non fiable. Il ne devient jamais autorité comptable, fiscale ou de marché. L'API valide côté serveur, le broker fictif décide de l'exécution et l'observateur indépendant conserve les évaluations privées.

## Conventions d'intégration

- l'application reste locale par défaut ;
- les appels inter-processus utilisent des contrats versionnés ;
- les timestamps canoniques sont en UTC ;
- les erreurs de disponibilité sont explicites ;
- toute donnée externe porte une provenance ;
- le code exécutable de l'agent n'est pas extensible depuis sa propre mémoire.

## Frontière M03 effectivement implémentée

M03 ajoute un registre comptable synthétique dans `capital.sqlite3` sans créer une seconde base ni un second ORM. Le domaine `domain/accounting` est pur. `LedgerService` accepte seulement des commandes normalisées et autorisées ; le repository persiste événements, transactions, lignes, révisions, réservations et mouvements exacts. `ProjectionService` reconstruit les états et `ReconciliationService` reste en lecture seule.

Les transactions postées sont append-only et les corrections passent par compensation. Les commandes diagnostiques ne sélectionnent pas le fonds officiel. Le rapport [`docs/reports/M03_FINANCIAL_VERIFICATION.md`](docs/reports/M03_FINANCIAL_VERIFICATION.md) détaille les preuves et les réserves.

## Frontière M04 effectivement implémentée

M04 ajoute un broker interne `PAPER` dans la même base et la même transaction SQLite que M03. `BrokerService` persiste ordres, événements, observations, exécutions, preuves d'exécution et idempotence via la migration `0003_broker`. Il ne possède aucun solde, coût de revient, journal ou mouvement financier propre : chaque fill appelle `LedgerService` via `bound_connection()` et M03 reste l'autorité unique.

Les ordres `MARKET`/`LIMIT`, `BUY`/`SELL` et `DAY`/`GTC`/`GTD` exigent une identité persistante, un prix/réservation explicite, une session synthétique et une clé d'idempotence. Les observations portent bid/ask, disponibilité, qualité, liquidité, provenance et session ; toute donnée future, stale, hors session, devise ou settlement non supporté est refusé ou maintenu en attente. Les montants, prix, spreads, slippage et commissions restent des `Decimal` sérialisés en texte.

Les fichiers de contrat JSON et le diagramme Mermaid sont dans [`docs/M04_BROKER.md`](docs/M04_BROKER.md) et [`docs/contracts/M04_JSON_CONTRACTS.md`](docs/contracts/M04_JSON_CONTRACTS.md). Le CLI M04 ne lance qu'une base temporaire synthétique.

## Frontière M05 effectivement implémentée

M05 ajoute `domain/valuation` et `ValuationService`, entièrement read-only vis-à-vis de M03/M04. La requête injecte `valuation_as_of`, `knowledge_cutoff`, `generated_at`, révision et politiques versionnées. `M03AccountingSnapshotAdapter` lit une projection/reconciliation cohérente puis construit un snapshot immutable; il ne poste ni ne répare.

Les prix et FX synthétiques sont sélectionnés par provenance, disponibilité, fraîcheur, unité et paire directe/inverse. Les valeurs manquantes restent `null`, les inconnues sont des issues structurées et les positions réservées sont valorisées sur la quantité détenue totale. `0004_valuation` ne persiste que des snapshots et preuves M05 insert-only; il ne crée pas de cash, coût, position, gain ou mouvement parallèle.

Les sorties M05 couvrent NAV, cash settled/réservé/disponible, résultats, rendement simple, allocations descriptives et liquidation strictement hypothétique. M07.1 traite séparément les corporate actions synthétiques et n'écrit dans M03 que via les services autorisés; M05 reste read-only depuis M07. Les cross-rates non documentés, fiscalité after-tax, risque complet, providers live, API et dashboard restent exclus.

## État vérifié et réserves

M03, M04 et M05 sont `*_COMPLETE_WITH_RESERVATIONS`; M06 est clôturé sous `M06_COMPLETE_WITH_RESERVATIONS`. Le futur chemin Windows `D:\HermesCapital` n'est pas cette copie. Windows natif, PowerShell, durabilité externe et livraison au propriétaire restent non prouvés.

## Frontière M06 effectivement implémentée

M06 ajoute `domain/market_data` et des services offline-first pour les observations externes. Les objets frozen couvrent observation scalaire, quote bid/ask, trade, OHLCV, FX, provenance, temporalité, qualité par scope et sessions. `ProviderInstrumentMapping` est versionné et refuse les identités ticker-only ambiguës.

Le catalogue de providers utilise `MarketDataProviderProtocol`. `SyntheticMarketProvider` est vérifié offline; Yahoo Finance, Kraken public, BCE et Frankfurter sont des adaptateurs publics déclarés mais `LIVE_NOT_VERIFIED`. Le verrou `HC_ENABLE_NETWORK_PROVIDERS=false` est global et aucun provider n'est appelé dans les tests ordinaires.

`market.sqlite3` est physiquement séparée de `capital.sqlite3`. La chaîne `market_0001_initial` est idempotente et possède des tables de providers, mappings, observations, révisions, issues, sessions, acquisitions et cache. Une correction ajoute une révision; elle ne remplace pas l'historique. `MarketDataService` normalise, filtre future/stale/ambiguë/incompatible, planifie un refresh déterministe et sélectionne selon cutoff et `AS_KNOWN`/`ECONOMIC_RECONSTRUCTION`.

`M05MarketDataAdapter` ne convertit que des sélections M06 admissibles en objets M05 et ne fait aucun appel réseau. `qualify_for_m04` ne soumet aucun ordre. M06 ne crée ni capital, ni solde, ni position, ni ordre, ni exécution, ni coût historique, ni transaction M03.

## Frontière M08 effectivement implémentée

M08 ajoute une façade FastAPI locale, versionnée `/api/v1`, sans déplacer les autorités financières. `FinancialCoreService` ne fait qu'orchestrer les repositories et services M03–M07.1 ; les routes n'écrivent pas de SQL métier et n'exposent aucune méthode générique de posting.

Le serveur `capital-core` écoute par défaut sur `127.0.0.1:8766`, avec un worker, `reload` et proxy headers désactivés. Liveness est anonyme ; readiness et routes métier exigent un bearer opaque et des permissions server-side. `0006_api_security` persiste principals, credentials hashés, idempotence et audit, mais n'est jamais appliquée au démarrage.

Les routes financières sont read-only sauf preview, soumission et annulation `PAPER` M04. Les snapshots M05 restent immuables, les observations M06 sont offline-first, et les corporate actions M07.1 passent par leurs services. Une dépendance runtime absente désactive la capacité ; aucune NAV complète n'est inventée.

## Suites hors périmètre

M07.1 est limité aux corporate actions synthétiques/offline documentées dans [`docs/architecture/m07_corporate_actions.md`](docs/architecture/m07_corporate_actions.md). Trading réel, comptes, scheduler permanent, worker autonome, MCP, dashboard, mémoire, stratégies, fiscalité complète, benchmarks privés, Hermes, Strata et expérience officielle restent hors périmètre. Aucun dépôt distant, authentification, push, commit automatique ou licence n'est créé par l'agent ; l'authentification locale M08 est limitée à son API et à sa CLI explicite.
