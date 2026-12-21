# ADR-006 — Isolation des environnements runtime

- **Statut :** accepté pour M01
- **Date :** 2026-12-20

## Contexte

Les tests et le développement ne doivent jamais écraser les résultats d'une expérience officielle. Le choix implicite d'un répertoire unique rendrait une erreur de l'agent dangereuse.

## Décision

Chaque exécution utilise un environnement explicite : `development`, `test` ou `experiment`. Le défaut est `development`. `experiment` nécessite une sélection et une confirmation explicites pour l'initialisation. Les tests peuvent fournir des répertoires temporaires propres à chaque scénario.

## Conséquences

- séparation physique des bases et logs ;
- aucune suppression automatique ;
- chemins déterministes et inspectables ;
- nécessité de transmettre l'environnement dans les futurs services ;
- meilleure protection contre un test lancé après le début officiel.
