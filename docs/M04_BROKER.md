# Broker M04 — architecture et vérification

**Statut : `M04_COMPLETE_WITH_RESERVATIONS`** — validation Linux complète ; Windows/PowerShell et déploiement externe restent `NOT_TESTED`.

## Flux autoritaire

```mermaid
sequenceDiagram
    participant C as Commande PAPER
    participant B as BrokerService
    participant R as BrokerRepository
    participant L as LedgerService M03
    participant DB as SQLite unique

    C->>B: SubmitOrderCommand
    B->>L: CreateCash/PositionReservation
    L->>DB: événements M03 dans BEGIN IMMEDIATE
    B->>R: ordre + événements + idempotence
    B-->>C: OPEN / replay
    C->>B: ProcessObservationCommand
    B->>B: session + disponibilité + bid/ask + limites
    B->>L: Acquisition/Disposal + consommation réservation
    L->>DB: posting M03 lié à la même transaction
    B->>R: execution + evidence + événement
    B-->>C: PARTIALLY_FILLED / FILLED
```

Le broker ne crée pas de mouvement financier parallèle. `LedgerService.bound_connection()` réutilise la connexion possédée par `BrokerService.atomic_write()` ; un rollback annule réservation, journal, exécution, preuve, événement et idempotence ensemble.

## Cycle de vie

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> VALIDATING
    VALIDATING --> ACCEPTED
    ACCEPTED --> OPEN
    OPEN --> PENDING_DATA: observation future/stale
    OPEN --> PENDING_MARKET: session fermée/halted
    PENDING_DATA --> OPEN: donnée admissible
    PENDING_MARKET --> OPEN: session ouverte
    OPEN --> PARTIALLY_FILLED: liquidité partielle
    PARTIALLY_FILLED --> PARTIALLY_FILLED: nouveau fill
    PARTIALLY_FILLED --> FILLED: quantité restante zéro
    OPEN --> FILLED: fill complet
    OPEN --> CANCELLED: annulation
    PARTIALLY_FILLED --> CANCELLED: annulation
    OPEN --> EXPIRED: échéance
    PARTIALLY_FILLED --> EXPIRED: échéance
    FILLED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Les transitions historiques sont append-only. Une correction comptable n'efface pas un fill ; elle utilise les mécanismes compensatoires M03.

## Temps et sessions

Une `MarketSession` porte un identifiant, des bornes UTC et un identifiant IANA. Une intention `DAY` doit référencer une session enregistrée ; son expiration est la fermeture de cette session. `GTC` est borné par `maximum_gtc_lifetime`, et `GTD` exige une échéance future explicite.

Une observation admissible doit respecter simultanément :

```text
available_at <= now
market_event_at <= now
recorded_at <= now
market_event_at >= accepted_at + execution_latency
now dans la session
data_quality non stale/invalid/missing
market_state OPEN ou CONTINUOUS
```

Aucune observation future ne peut donc fixer un fill antérieur. Les observations refusées/attendues conservent leur reason code ; une nouvelle tentative est possible lorsqu'une condition temporelle devient vraie.

## Prix et exactitude

- BUY utilise l'ask lorsqu'il existe ; SELL utilise le bid ; sinon un `last/open` explicite ;
- le spread exact est `ask - bid` lorsque les deux côtés existent ;
- le slippage est une politique `Decimal` et le prix est arrondi au tick dans le sens défavorable ;
- la commission est calculée par la classe d'instrument, en EUR, sans flottant ;
- la réserve BUY couvre la borne de prix et le slippage configuré ;
- bid, ask, référence, spread, slippage, liquidité et provenance sont conservés dans l'evidence JSON/texte.

Toute absence non supportée est rejetée ou signalée. Le terme `SMALL_ORDER_ASSUMPTION`, lorsqu'aucune liquidité n'est fournie par une fixture, reste explicite dans l'evidence et n'est jamais présenté comme une profondeur de marché réelle.

## Persistance et reprise

Les tables de la migration `0003_broker` sont :

- `orders` : état opérationnel et références de politique ;
- `order_events` : transitions immuables ;
- `broker_executions` : fills et référence transactionnelle M03 ;
- `execution_evidence` : observation et hypothèses exactes ;
- `broker_idempotency_records` : hash et résultat sérialisé ;
- `market_observations` : observation synthétique et liquidité consommée.

La session d'une intention est conservée dans l'événement `ORDER_SUBMITTED` et l'observation est conservée avec sa provenance. Une nouvelle instance reconstitue donc l'identité depuis SQLite ; elle ne dépend pas d'un cache mémoire pour l'autorité.

## Contrats et CLI

Les contrats JSON versionnés sont documentés dans [`docs/contracts/M04_JSON_CONTRACTS.md`](contracts/M04_JSON_CONTRACTS.md). La démo isolée est :

```text
capital broker demo --json
```

Elle retourne `PAPER / SYNTHETIC / OFFLINE`, une référence `M03_LEDGER_ONLY`, un fill et les états `PASS` des réconciliations broker et ledger. Elle ne sélectionne pas une base runtime et ne contacte aucun réseau.
