# ADR-007 — Decimal, précision et arrondis métier

- **Statut :** accepté pour M02
- **Date :** 2026-12-20

## Contexte

Les montants, prix, quantités et taux financiers ne doivent pas subir les erreurs binaires de `float`, ni dépendre du contexte global Decimal de l'appelant.

## Décision

Utiliser `Decimal` dans les Value Objects, refuser float/bool/non-fini, effectuer les opérations dans un contexte local de 50 chiffres significatifs et n'arrondir qu'avec un quantum et une politique explicites.

## Alternatives

- float : rejeté pour les valeurs financières ;
- contexte Decimal global : rejeté car il crée des effets de bord ;
- entier mis à l'échelle dans le domaine : reporté au stockage ;
- bibliothèque numérique lourde : inutile à M02.

## Conséquences

Les résultats sont reproductibles et précis. Le stockage exact SQLite reste une décision distincte. Les règles de règlement et de fiscalité devront choisir leur quantum explicitement.
