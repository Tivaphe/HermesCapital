# Modèle métier financier

## Statut

M02 implémente les Value Objects et entités métier fondamentales en mémoire. Le domaine n'importe ni SQLAlchemy, ni Pydantic, ni FastAPI, ni fournisseur de marché. Le ledger, les ordres et la valorisation restent planifiés.

## Relations principales

```mermaid
classDiagram
    Experiment "1" --> "0..*" Fund
    Fund "1" --> "0..*" Account
    Fund "1" --> "0..*" Position
    Fund "1" --> "1..*" InvestmentMandate
    Fund "1" --> "0..*" RiskPolicy
    Fund "1" --> "0..*" SustainabilityPolicy
    Account "1" --> "0..*" CashBalance
    Position "1" --> "1" FinancialInstrument
    FinancialInstrument "1" --> "1..*" InstrumentListing
    InstrumentListing "1" --> "1" TradingVenue
    InstrumentListing "1" --> "0..*" Price
```

## Primitives

- `Money` : montant signé et code monétaire, sans conversion implicite ;
- `Quantity` : quantité détenue non négative ;
- `Percentage`, `Rate`, `BasisPoints` : conventions explicites ;
- `Provenance` : source, observation, disponibilité et validité ;
- identifiants préfixés construits sur UUID ;
- horodatages aware normalisés en UTC.

## Devises et change

`CurrencyRegistry` est un snapshot extensible des devises de règlement. Il comprend les principales devises de la configuration et `KWD` pour vérifier trois décimales. Les cryptoactifs ne sont pas des devises ISO.

`ExchangeRate` exprime `BASE/QUOTE = rate`, vérifie un taux strictement positif et distingue l'instant de marché de l'instant de disponibilité.

## Instrument, listing, place

`FinancialInstrument` porte une identité stable, des identifiants externes facultatifs, des expositions et un statut historique. `InstrumentListing` porte la place, le symbole local, l'unité de cotation et les contraintes de quantité. Un symbole n'est jamais utilisé comme identité.

```mermaid
flowchart LR
    I[FinancialInstrument\nidentité stable] --> L1[Listing EUR]
    I --> L2[Listing USD]
    L1 --> V1[TradingVenue A]
    L2 --> V2[TradingVenue B]
    L1 --> P1[Price EUR]
    L2 --> P2[Price USD]
```

`QuoteUnit` permet de représenter une cotation en pence : `1250 GBp × 0.01 = 12.50 GBP`.

## Prix et provenance

`Price` est une observation positive et sourcée. Il porte `PriceType`, niveau d'ajustement, événement de marché et disponibilité. Un prix ajusté ne devient pas un prix exécutable. Une absence de prix reste une absence.

## Comptes et positions

`Account` identifie une enveloppe simulée. `CashBalance` protège contre le solde et la réservation négatifs. `Position` conserve quantité, réservation, coût et dates sans créer de ledger. Les positions à quantité nulle peuvent rester dans l'historique.

## Fonds et expériences

`Experiment` décrit un protocole. `Fund` décrit un capital fictif en mode `PAPER` et possède un cycle de vie contrôlé. Une perte de 90 % ou une trésorerie nulle ne déclenche aucun reset ni épuisement automatique en M02.

## Mandats et politiques

`InvestmentMandate`, `RiskPolicy`, `SustainabilityPolicy` et `CostPolicy` sont gelés et versionnés. Les collections sont tuples/frozensets. Le mandat du propriétaire est distinct de la stratégie future de l'agent.

## Adaptation de configuration

`services/domain_configuration.py` transforme une configuration M01 validée en graphe de domaine **draft** en mémoire. L'adaptateur ne crée ni base, ni fonds officiel, ni transaction.

## Frontières M03+

Le ledger deviendra la source de vérité des comptes et positions opérationnels. Le broker fictif contrôlera les ordres. La valorisation consommera des `Price` admissibles. Aucune de ces responsabilités n'est cachée dans les entités M02.
