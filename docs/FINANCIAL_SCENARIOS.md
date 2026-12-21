# Scénarios financiers déterministes

Les scénarios M02 utilisent uniquement des données synthétiques et les Value Objects du domaine. Aucun ledger, broker ou fournisseur réseau n'est requis.

## Résultats de référence

| Scénario | Résultat attendu |
|---|---|
| EUR/USD | 100 EUR à 1,10 = 110 USD ; inverse = 100 EUR |
| Action fractionnée | 3,5 × 220 USD = 770 USD = 700 EUR à 1,10 |
| Cotation pence | 1 250 GBp = 12,50 GBP ; 10 unités = 125 GBP |
| Crypto | 0,000125 × 80 000 EUR = 10 EUR |
| Multi-listing | un InstrumentId, deux ListingId, devises et prix distincts |
| Perte 90 % | un fonds actif conserve son identité, sans reset automatique |
| Trésorerie nulle | cash 0 EUR ne déduit pas l'épuisement économique |
| Donnée tardive | disponibilité 10:15 exclut l'usage à 10:00 |
| Mandats successifs | V2 référence V1 sans modifier V1 |
| Contexte Decimal | une précision globale réduite ne tronque pas le calcul contrôlé |

## Scénario temporel

```mermaid
sequenceDiagram
    participant M as Marché
    participant D as Décision
    participant S as Système
    M->>S: événement 09:45 UTC
    D->>S: décision 10:00 UTC
    M->>S: donnée disponible 10:15 UTC
    S-->>D: donnée inadmissible à 10:00
```

## Scénario multi-listing

```mermaid
flowchart LR
    I[Instrument ETF synthétique]
    I --> A[Listing EUR / Venue A]
    I --> B[Listing USD / Venue B]
    A --> PA[Prix EUR]
    B --> PB[Prix USD]
```

## Scénario fonds

Le domaine M02 ne possède pas de valeur de marché globale. Il peut donc représenter un fonds initialisé à 10 000 EUR et un statut `ACTIVE`, mais ne déclare ni faillite ni épuisement sur une simple absence de cash. Les décisions de valorisation sont réservées à M05.

Les tests exécutés sont dans `backend/tests/financial/`.
