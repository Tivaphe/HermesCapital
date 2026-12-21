# Intégration Hermes et Strata

## Statut

Aucune intégration n'est active au jalon M00. Ce document constitue une frontière de conception et non une affirmation sur les capacités exactes d'une installation locale.

## Principes

- utiliser un profil Hermes dédié au développement puis un profil financier séparé ;
- ne jamais modifier l'installation existante sans autorisation ;
- vérifier les endpoints et paramètres dans la version réellement installée ;
- ne pas dépendre d'une capacité non observée ;
- garder la comptabilité hors du modèle ;
- utiliser MCP comme contrat contrôlé, pas comme accès direct à SQLite.

## Strata

La configuration cible référence un endpoint local Strata, mais son URL, son modèle et ses capacités doivent être confirmés dans l'installation. Aucun téléchargement de modèle et aucun fallback distant ne doit être ajouté automatiquement.

## Cloisonnement prévu

```text
Hermes dev profile ── MCP local contrôlé ── capital-core
                                           │
                                           ├── ledger
                                           ├── market adapters
                                           └── paper broker

observer privé ───────────── accès séparé ───── résultats cachés
```

Le profil financier pourra lire l'état et demander une action ; il ne recevra pas de permission de modifier les composants de confiance.

## Activation progressive

1. tester le contrat MCP avec fixtures synthétiques ;
2. vérifier authentification et autorisation ;
3. connecter un profil de développement sans planification ;
4. exécuter des sessions manuelles observées ;
5. auditer les journaux et les refus ;
6. seulement ensuite étudier une planification limitée.

## Interdictions

Pas de cron autonome, de service Windows, de modification du profil personnel, d'accès au navigateur ou de lancement financier automatique avant M15/M16 et une validation de sécurité.
