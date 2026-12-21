# Modèle des instruments

## Identité

L'identifiant interne `InstrumentId` est stable et différent des symboles, ISIN et identifiants de fournisseurs. L'ISIN est optionnel, validé par format et clé de contrôle lorsqu'il est fourni. Les cryptoactifs peuvent ne pas avoir d'ISIN.

## Instrument et listing

```mermaid
classDiagram
    FinancialInstrument "1" o-- "0..*" InstrumentListing
    InstrumentListing "1" --> "1" TradingVenue
    InstrumentListing "1" --> "1" QuoteUnit
    InstrumentListing "1" o-- "0..*" Price
    FinancialInstrument --> InstrumentIdentifiers
    FinancialInstrument --> Eligibility
```

Un même instrument peut avoir deux listings EUR/USD. Les prix, fuseaux horaires, contraintes et statuts appartiennent au listing. La fongibilité et la négociabilité entre listings ne sont jamais supposées.

## Classification

La nature structurelle (`EQUITY`, `ETF`, `CRYPTO_ASSET`, `REIT`, `ETC`, `ETN`, `OTHER_LISTED_PRODUCT`) est distincte des expositions (`EQUITIES`, `BONDS`, `COMMODITIES`, `CRYPTO`, etc.). Les valeurs inconnues sont explicites.

Un ETF obligataire reste un ETF. Un produit exposé à l'or n'est pas automatiquement un ETF. Un ETF immobilier n'est pas automatiquement un REIT.

## Cryptoactifs

`CryptoAssetMetadata` porte symbole, réseau, adresse éventuelle, type et décimales techniques. BTC, WBTC, ETH, tokens enveloppés, USD, USDT et USDC ne sont pas assimilés. M02 ne gère ni wallet, ni clés, ni custody, ni blockchain.

## Produits inverses

`InverseProductMetadata` décrit direction, cible, fréquence de réinitialisation, dépendance au chemin et objectif. Un produit inverse quotidien peut être représenté avec une éligibilité inconnue ; il n'est pas autorisé par défaut.

## Prix

`Price` distingue `CLOSE`, `LAST`, `BID`, `ASK`, `MID`, `REFERENCE`, etc., et `RAW`, `SPLIT_ADJUSTED`, `TOTAL_RETURN_ADJUSTED`, `UNKNOWN`. Un prix positif observé ne constitue pas automatiquement un prix d'exécution.

## Éligibilité

`Eligibility` est contextualisée par juridiction, investisseur, compte, source et période. `UNKNOWN` et `REQUIRES_REVIEW` ne deviennent pas `ELIGIBLE`. M02 ne prétend pas implémenter la réglementation complète.

## Instruments historiques

Un instrument `SUSPENDED`, `DELISTED` ou `MATURED` reste représentable afin de conserver une position ou un historique. L'absence d'un prix ne le supprime pas et ne vaut pas zéro.
