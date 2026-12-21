# ADR-001 — Architecture local-first

- **Statut :** accepté
- **Date :** 2026-12-20

## Contexte

Le projet doit rester exploitable sur une machine personnelle, limiter les coûts et préserver les données de l'expérience.

## Décision

L'inférence, la comptabilité, le dashboard et le stockage sont locaux par défaut. Les appels externes sont limités aux données publiques autorisées et doivent être traçables. Aucun fournisseur d'inférence payant ne constitue un fallback automatique.

## Conséquences

- fonctionnement possible hors ligne pour le cœur ;
- tests déterministes ;
- gestion explicite des données retardées ou absentes ;
- charge de maintenance locale et de sauvegarde ;
- nécessité de vérifier les licences des fournisseurs.
