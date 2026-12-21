# Opérations

## État initial

Au jalon M00, Hermes Capital n'est pas un service et ne se lance pas en arrière-plan. Il n'y a ni cron, ni tâche Windows, ni processus worker.

## Répertoires runtime

Les données vivantes sont prévues sous `runtime/` : bases, cache, espace de travail agent, rapports, logs, sauvegardes et temporaires. Ce répertoire est exclu de Git et ne doit pas contenir de secrets versionnables.

## Cycle de vie futur

1. diagnostiquer l'environnement ;
2. vérifier les versions et ports ;
3. ouvrir explicitement les services nécessaires ;
4. vérifier la santé ;
5. exécuter des sessions limitées ;
6. arrêter proprement ;
7. sauvegarder avant migration ;
8. restaurer uniquement avec un rapport et une vérification d'intégrité.

## Sauvegardes

Les sauvegardes doivent être cohérentes, horodatées, testées en restauration et séparées des données officielles. Une sauvegarde ne doit pas écraser automatiquement une expérience existante.

## Ressources

Le mode cible est priorité arrière-plan, une session LLM à la fois, délégation limitée, heures calmes et abandon d'une session devenue obsolète. Les activités personnelles restent prioritaires.

## Incidents

Un incident doit conserver le contexte technique sans inclure de données privées. En cas de doute : arrêter l'automatisation, préserver le runtime, ne pas corriger l'historique à la main et produire un rapport.

## État M00

Seule la documentation opérationnelle existe. Aucun mécanisme de sauvegarde, restauration, démarrage ou arrêt n'est implémenté.
