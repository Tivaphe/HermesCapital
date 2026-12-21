# ADR-004 — Données de marché avec provenance

- **Statut :** accepté pour la conception, fournisseurs à déterminer
- **Date :** 2026-12-20

## Contexte

Les données gratuites peuvent être retardées, corrigées, incomplètes ou indisponibles. Une simulation biaisée par des données futures serait sans valeur.

## Décision

Chaque observation conserve source, horodatage de marché, disponibilité, récupération, qualité et mode d'ajustement. Le moteur vérifie que la donnée était disponible au moment de la décision. Les valeurs manquantes et périmées sont visibles et ne deviennent jamais zéro par défaut.

## Conséquences

- schéma de provenance plus riche ;
- cache local nécessaire ;
- intégrations réseau séparées des tests hors ligne ;
- comparabilité améliorée ;
- fournisseur concret à choisir après vérification de licence et de couverture.
