# ADR-003 — Isolation de l'agent

- **Statut :** accepté
- **Date :** 2026-12-20

## Contexte

Un prompt, un profil d'agent ou un plugin Python ne constitue pas une frontière de sécurité suffisante. L'agent peut recevoir du contenu externe hostile et produire une demande incorrecte.

## Décision

L'agent est un client non fiable. Les permissions importantes sont appliquées dans le serveur, les services et le système de fichiers. Le code, le ledger, les contraintes de risque, les règles fiscales, les benchmarks privés et les politiques d'autorisation sont hors de son écriture.

## Conséquences

- contrats d'outils explicites ;
- refus côté serveur ;
- séparation des bases et permissions OS ;
- tests d'attaque et de prompt injection ;
- activation progressive de Hermes.
