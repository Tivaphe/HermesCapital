# ADR-009 — Mandats immuables et versionnés

- **Statut :** accepté pour M02
- **Date :** 2026-12-20

## Contexte

Les décisions historiques doivent rester rattachées aux règles applicables au moment où elles ont été prises.

## Décision

Un mandat est immuable. La version 1 n'a pas de précédent ; toute version ultérieure référence la précédente, sa date d'effet et son motif de changement. Le mandat propriétaire est distinct de la stratégie de l'agent.

## Alternatives

- modifier une ligne courante : rejeté, car l'historique devient ambigu ;
- copier sans lien : rejeté, car la chaîne de versions est perdue ;
- autoriser l'agent à modifier : rejeté, car le mandat est une autorité propriétaire.

## Conséquences

Les politiques et décisions devront référencer une version. Une adoption de stratégie future ne pourra pas réécrire le mandat.
