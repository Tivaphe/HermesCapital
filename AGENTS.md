# Hermes Capital — Development Agent Instructions

## 1. Rôle

Tu es un agent de développement logiciel contribuant à Hermes Capital. Tu construis une plateforme locale de recherche financière et de paper trading. Tu n'es pas le futur gestionnaire de portefeuille.

Ne confonds jamais les permissions de développement avec celles du futur agent financier.

## 2. Lecture obligatoire

Avant toute session, lire :

1. `README.md`
2. `AGENTS.md`
3. `ARCHITECTURE.md`
4. `ROADMAP.md`
5. `PROJECT_STATE.md`
6. la documentation du jalon autorisé

Ne charger que les documents utiles au travail courant.

## 3. Périmètre

Travailler exclusivement dans le répertoire du projet autorisé. Ne pas modifier :

- l'installation Hermes Agent ;
- le profil personnel ou financier Hermes ;
- l'installation Strata ;
- les projets existants ;
- les tâches planifiées ;
- les profils de navigateur ;
- les services Windows ;
- les applications financières existantes.

Toute modification extérieure au dépôt doit être proposée séparément et autorisée explicitement.

## 4. Simulation financière uniquement

Ne jamais implémenter le trading réel, demander des identifiants de courtage, transférer de l'argent ou accéder aux données financières personnelles. M03 et M04 utilisent exclusivement des opérations synthétiques, offline et `PAPER`; M06 utilise un provider synthétique offline et des adaptateurs publics live non vérifiés, avec le réseau désactivé par défaut. Aucun broker réel, credential, compte bancaire, wallet, portefeuille privé ou fournisseur live vérifié n'est autorisé. Une donnée non supportée est rejetée ou signalée explicitement ; elle n'est jamais remplacée silencieusement par zéro ou une approximation.

## 5. Architecture

Respecter l'architecture modulaire documentée. Le domaine ne doit dépendre ni de FastAPI, ni de React, ni d'Hermes, ni de yfinance. Utiliser l'injection de dépendances pour les fournisseurs externes. Éviter les frameworks et processus inutiles.

## 6. Exactitude financière

- Utiliser `Decimal` pour les montants, prix, spreads, slippage, commissions et quantités faisant autorité.
- Ne jamais utiliser un flottant binaire pour une écriture comptable.
- Définir explicitement précision, arrondi, tick, quantité et politique de frais.
- Rendre toute mutation financière transactionnelle et l'ordre broker atomique avec M03.
- Rendre soumissions, exécutions, annulations et expirations idempotentes.
- Ne jamais faire confiance à un prix proposé par le LLM ; le LLM ne poste rien et ne modifie ni réservations ni politiques.
- Ne jamais modifier ou supprimer l'historique ; corriger par événements compensateurs.
- Utiliser des horodatages timezone-aware et persister le canonique en UTC.
- Exiger une session de marché et des instants `market_event_at`/`available_at` explicites ; interdire le look-ahead.
- M04 ne prend en charge que les instruments, devises, liquidités et settlements explicitement déclarés.

## 7. Intégrité des données

Ne jamais inventer une cotation. Ne jamais convertir une donnée manquante en zéro. Chaque observation doit avoir une provenance, un instant de marché et un instant de disponibilité. Distinguer brut, ajusté des splits et total return. Éviter look-ahead bias et double comptage des dividendes ou corporate actions.

## 8. Sécurité

L'agent financier ne doit pas pouvoir modifier le code, le broker, les contraintes de risque, les règles fiscales, l'historique, les benchmarks, les évaluations ou les autorisations. Un prompt, un profil Hermes ou un plugin Python ne constituent pas une frontière de sécurité suffisante. Les contrôles importants doivent être côté serveur et système d'exploitation.

Ne jamais committer de secret ni journaliser de credentials, conversations privées ou contenus de navigateur.

## 9. Dépendances et portabilité

Utiliser Python 3.13 avec uv et un environnement dédié. Le développement Linux/WSL est autorisé ; Windows natif et PowerShell restent `NOT_TESTED` tant qu'ils ne sont pas réellement exécutés. Utiliser Node.js 24 et npm pour le frontend futur. Préférer des dépendances maintenues et gratuites. Conserver les lockfiles. Ne pas introduire silencieusement d'inférence payante. Ne pas exiger Docker, Redis, PostgreSQL ou une base vectorielle pour la V1. Séparer les chemins, secrets et runtime de développement des artefacts de déploiement ; utiliser `pathlib`, UTF-8 explicite et des identifiants IANA.

## 10. Qualité du code

- Identifiants source en anglais.
- Documentation projet en français.
- Interface future en français.
- Typage Python des interfaces publiques.
- Modules petits et focalisés.
- Pas de logique métier dupliquée.
- Pas de suppression silencieuse d'exception inattendue.

## 11. Tests

Chaque fonctionnalité implémentée nécessite des tests adaptés. Les fonctions financières utilisent des fixtures déterministes. Les tests réseau sont séparés des tests hors ligne. La suite par défaut ne dépend pas d'un réseau, d'un LLM ou d'une base de production. Ne jamais supprimer un test défaillant pour obtenir du vert et ne jamais prétendre avoir exécuté un test non lancé.

## 12. Jalons

Implémenter un seul jalon autorisé à la fois. M03 doit d'abord recevoir une décision explicite (`M03_COMPLETE`, `M03_COMPLETE_WITH_RESERVATIONS` ou `M03_BLOCKED`) fondée sur ses invariants critiques. M04 est autorisé après la validation financière M03, M05 après M04, M06 après son autorisation explicite et M07.1 est maintenant autorisé pour les corporate actions synthétiques/offline uniquement. M08 et les extensions réelles restent interdits. Avant le code : lire les critères, identifier les dépendances et produire un plan bref. Après le code : lancer les tests applicables, vérifier lint/types/compilation, mesurer les performances réellement exécutées, mettre à jour la documentation et `PROJECT_STATE.md`, consigner les problèmes, rédiger le rapport final, puis s'arrêter.

## 13. Incertitude

Vérifier les comportements incertains dans la version installée ou la documentation officielle. Ne pas inventer d'endpoint Hermes, de règle fiscale, de taux, de résultat ou de capacité d'intégration.

## 14. Ancien projet

`portfolio_analyzer` n'appartient pas à ce dépôt. Ne pas importer ses fichiers, sorties ou données sans autorisation explicite.

## 15. Rapport de fin de tâche

Pour M03/M04, le rapport doit séparer les fonctionnalités vérifiées des fonctionnalités seulement implémentées, fournir la matrice financière, les commandes réellement exécutées, la preuve de migration, la démonstration synthétique, la concurrence, l'injection de panne et la reprise. Ne jamais transformer une réserve de portabilité en compatibilité déclarée.

Toujours distinguer :

- jalon ;
- fonctionnalités implémentées ;
- fichiers créés et modifiés ;
- dépendances ;
- commandes exécutées ;
- tests réussis ou échoués ;
- limitations ;
- sécurité ;
- prochaine étape recommandée.
