# ADR-008 — Séparer instrument, listing et place

- **Statut :** accepté pour M02
- **Date :** 2026-12-20

## Contexte

Un instrument peut être coté plusieurs fois, dans plusieurs devises, avec des symboles, contraintes et prix différents.

## Décision

`FinancialInstrument` porte l'identité et l'exposition économique. `InstrumentListing` porte le symbole local, la place, l'unité de cotation et les contraintes. `TradingVenue` porte la place. `Price` référence un listing.

## Alternatives

- symbole comme clé : rejeté, car mutable et fournisseur-dépendant ;
- une ligne instrument par cotation : rejeté, car cela duplique l'exposition ;
- mapping implicite entre listings : rejeté, car la fongibilité n'est pas automatique.

## Conséquences

Le modèle est plus riche mais empêche les doubles instruments et les conversions silencieuses. Les prochains fournisseurs devront mapper leurs symboles vers ces identifiants.
