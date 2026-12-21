# Architecture mémoire

## Objectif

La mémoire doit améliorer la continuité sans devenir une source d'autorité comptable ou une permission implicite. Elle conserve des connaissances et des décisions versionnées, pas un accès libre à toutes les données.

## Niveaux

| Niveau | Contenu | Autorité |
|---|---|---|
| Constitution | objectifs, limites, sécurité | propriétaire |
| Procédures | règles financières et opérationnelles | développeur |
| Mandat | univers, limites et préférences | propriétaire validé |
| Stratégie | méthodes versionnées | agent dans un espace contrôlé |
| Connaissances | dossiers de recherche et sources | agent sous provenance |
| Épisodes | décisions, résultats et révisions | système |
| Évaluations | performance et benchmarks privés | observateur |

## Types de mémoire

- mémoire de travail de session ;
- mémoire épisodique des décisions ;
- mémoire sémantique des concepts ;
- mémoire procédurale des méthodes autorisées ;
- mémoire négative des erreurs et invalidations.

## Provenance et cycle de vie

Chaque entrée conserve auteur, date, source, confiance, version, statut et liens vers les décisions. Une entrée peut être proposée, validée, obsolète, rejetée ou archivée. L'agent ne supprime pas silencieusement une entrée ; il la corrige par une nouvelle version.

## Rétention

Les journaux financiers et décisions officielles sont conservés selon une politique définie par le propriétaire. Les contenus temporaires et les caches ont une durée différente. Les données privées de l'observateur restent séparées.

## Retrieval

La récupération doit être bornée par la session, le mandat, la pertinence et les permissions. Un document récupéré ne peut pas redéfinir les règles système. Les résultats doivent afficher leurs sources et leur fraîcheur.

## État M00

Aucune mémoire persistante ni base de recherche n'est implémentée.
