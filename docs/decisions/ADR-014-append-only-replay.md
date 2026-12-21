# ADR-014 — Historique append-only et projections reconstructibles

- **Statut :** accepté pour M03
- **Date :** 2026-12-20

## Contexte

Une position ou un solde courant peut être pratique mais ne suffit pas pour un audit, un replay historique ou l'analyse d'une panne. Les écritures postées ne doivent pas disparaître.

## Décision

Les événements, transactions, lignes, révisions, mouvements de quantité, coûts, cash et réservations sont persistés comme historique append-only. Des triggers SQLite refusent les mises à jour/suppressions interdites. Les valeurs dérivées sont reconstruites par `ProjectionService` depuis les mouvements autoritaires.

Une correction est une transaction de compensation `REVERSAL`, avec raison, autorisation et référence de l'écriture originale. La réconciliation est en lecture seule et ne répare jamais l'historique automatiquement.

## Conséquences

Le stockage est plus volumineux et les lectures demandent un replay. En contrepartie, le trial balance, les positions et les réservations sont vérifiables, bornables par séquence et restaurables depuis une copie SQLite cohérente.
