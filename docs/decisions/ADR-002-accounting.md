# ADR-002 — Ledger événementiel et autorité comptable

- **Statut :** accepté
- **Date :** 2026-12-20

## Contexte

Un état mutable ou un JSON modifiable par l'agent ne permet pas d'attribuer correctement une perte à une décision plutôt qu'à un bug.

## Décision

Les opérations financières sont représentées par des événements et des écritures équilibrées. Les positions et liquidités sont des vues reconstruites ou matérialisées à partir de ces écritures. Une correction passe par une écriture compensatrice. Le moteur, et non l'agent, décide du règlement.

## Conséquences

- audit et reconstruction ;
- idempotence nécessaire ;
- migrations et règles de précision explicites ;
- implémentation plus exigeante que des fichiers plats ;
- meilleure séparation entre intelligence et comptabilité.
