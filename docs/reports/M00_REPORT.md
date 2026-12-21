# Rapport M00 — Initialisation

## Statut

**Validé pour poursuivre M01 dans l'espace de travail de développement.**

## Réalisé

- arborescence modulaire ;
- documentation principale et décisions architecturales ;
- configuration de fonds fictif ;
- manifeste Python ;
- objet `Money` basé sur `Decimal` ;
- tests unitaires monétaires ;
- séparation Git du runtime ;
- aucun service, agent, réseau ou intégration externe.

## Vérifications M00

- Python système : 3.13.18 ;
- tests initiaux : 15 réussis ;
- TOML et YAML : valides ;
- compilation Python : réussie ;
- `uv`, Ruff et mypy n'étaient pas disponibles dans l'image initiale ;
- aucun commit Git automatique.

## Écart connu

Le linting et le typage complets ont été différés jusqu'à la création de l'environnement uv de M01. Aucun code financier ou service autonome n'était concerné par cet écart.
