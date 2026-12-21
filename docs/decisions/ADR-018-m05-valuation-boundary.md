# ADR-018 — Frontière de valorisation M05

- **Statut** : accepté pour M05
- **Date** : 2026-12-20

## Contexte

La NAV doit combiner état comptable, observations de marché synthétiques et FX sans créer une comptabilité concurrente ni utiliser d'information future.

## Décision

Le domaine M05 reçoit des snapshots immuables et des observations entièrement injectées. `ValuationService` est read-only et indépendant de SQLAlchemy. M03 est lu via un adaptateur qui capture une révision cohérente; la persistance M05 éventuelle est insert-only dans une migration distincte. Les inconnues restent nulles et les issues sont structurées.

## Conséquences

La répétition est déterministe et auditable. Les prix live, cross-rates, fiscalité after-tax, corporate actions, performance analytics complète et risque complet restent hors scope. Une NAV partielle est préférable à un montant plausible mais non démontré.
