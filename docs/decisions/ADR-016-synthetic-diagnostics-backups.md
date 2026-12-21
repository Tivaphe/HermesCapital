# ADR-016 — Diagnostics synthétiques et sauvegarde SQLite locale

- **Statut :** accepté pour M03
- **Date :** 2026-12-20

## Décision

Les commandes `capital ledger status`, `accounts`, `history`, `replay`, `trial-balance`, `reconcile` et `backup` sont des outils diagnostiques. Elles ne sélectionnent pas de fonds officiel et n'écrivent pas dans le ledger ; seule `demo` crée une base temporaire synthétique explicitement isolée.

La sauvegarde utilise l'API native SQLite et un contrôle d'intégrité. La restauration est une opération locale explicite vers une cible choisie. Ni une base runtime ni une archive dans le workspace ne constituent une preuve de sauvegarde externe durable ou de réception par le propriétaire.

## Conséquences

Le laboratoire peut vérifier un ledger sans lancer une expérience. Les opérateurs doivent fournir une cible et conserver séparément les manifestes/checksums. Windows natif, PowerShell et stockage durable hors sandbox restent à valider par exécution réelle.
