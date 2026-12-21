# ADR-011 — Séparer objets métier et persistance

- **Statut :** accepté pour M02
- **Date :** 2026-12-20

## Contexte

Les invariants du domaine doivent être testables hors ligne et ne doivent pas dépendre des tables SQLite, de SQLAlchemy ou de l'agent.

## Décision

Les entités et Value Objects M02 sont des dataclasses pures. Les adaptateurs de configuration et les futurs mappers seront placés dans les services/infrastructures. M02 ne crée pas de modèles ORM financiers.

## Conséquences

Les tests sont rapides et déterministes. Les mappers futurs devront conserver les Decimal, identifiants, enums et timestamps sans perte. Les migrations financières seront introduites avec les règles correspondantes.
