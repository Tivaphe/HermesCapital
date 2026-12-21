# Critères d'acceptation

## Règle générale

Une fonctionnalité n'est « réalisée » que si elle est implémentée, testée, documentée et visible dans `PROJECT_STATE.md`.

## M00 — Initialisation

- dépôt structuré ;
- documentation principale présente ;
- architecture lisible par un nouvel agent ;
- configuration financière de référence présente ;
- aucun secret dans les fichiers versionnables ;
- `runtime/` exclu de Git ;
- objet monétaire testé ;
- aucun changement hors dépôt ;
- aucun processus autonome ;
- écarts et outils manquants consignés.

## M01 — Socle technique

- configuration typée ;
- chemins runtime explicitement résolus ;
- logging structuré sans secrets ;
- SQLite initialisé en WAL ;
- migrations versionnées ;
- modèle d'erreur commun ;
- diagnostic hors ligne ;
- tests de démarrage et de fermeture propres.

## M02/M03 — Domaine et comptabilité

- identifiants stables ;
- monnaies et précisions explicites ;
- écritures équilibrées ;
- transaction atomique ;
- reconstruction historique ;
- corrections compensatrices ;
- idempotence démontrée ;
- aucune position négative non autorisée.

## M02 — Modélisation financière

- domaine indépendant des infrastructures ;
- devises enregistrées et cryptoactifs distincts ;
- `Money`, `Quantity`, ratios et taux en `Decimal` ;
- contexte de calcul local et arrondi explicite ;
- instruments séparés des listings et places ;
- prix sourcés avec disponibilité temporelle ;
- éligibilité inconnue distincte de l'autorisation ;
- comptes, cash et positions non négatifs ;
- fonds `PAPER` et expériences distincts ;
- mandats et politiques immuables/versionnés ;
- coûts conservés comme hypothèses configurables ;
- sérialisation sans float ;
- fixtures synthétiques et scénarios déterministes ;
- aucun modèle ORM financier ni fournisseur réseau ajouté ;
- tests précédents conservés.

## Intégrations ultérieures

Chaque jalon devra ajouter ses propres critères avant implémentation. Les intégrations Hermes, MCP et planification nécessitent en plus un audit de permissions et un test de refus.
