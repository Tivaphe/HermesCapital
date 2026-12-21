# Spécification fonctionnelle

## 1. Finalité

Hermes Capital est un laboratoire de recherche personnel qui mesure le comportement d'un agent IA local lorsqu'il reçoit la responsabilité d'un portefeuille fictif, de recherches économiques et d'une méthode de décision versionnée.

La comptabilité et l'évaluation sont déterministes. L'agent n'a pas le pouvoir de falsifier son état.

## 2. Périmètre fonctionnel cible

### Fonds et comptabilité

- un ou plusieurs `fund_id` permanents ;
- devise de référence EUR ;
- capital initial paramétrable ;
- liquidités, positions, créances et dettes ;
- événements comptables équilibrés ;
- corrections par événements compensateurs ;
- historique immuable et reproductible.

### Instruments

Actions, ETF, crypto-actifs, ETF obligataires, produits cotés de matières premières et immobilier coté sont autorisés par défaut. Options, futures, ventes à découvert et marge sont désactivés dans la configuration initiale.

### Recherche et décisions

Une session peut consulter des données de marché, des recherches, des risques et la mémoire autorisée. Une décision conserve des faits, des éléments contradictoires, des sources, des hypothèses, des conditions d'invalidation et une date de revue.

### Observation

L'observateur calcule les performances, conserve les benchmarks privés et évalue les décisions sans donner à l'agent accès à ses résultats privés avant que le protocole ne le prévoie.

## 3. Non-objectifs de la V1

- trading réel ;
- conseil financier au public ;
- gestion d'un patrimoine réel ;
- exécution d'ordres réels ;
- accès aux comptes ou aux clés personnelles ;
- agent capable de modifier son code ou ses permissions ;
- dépendance obligatoire à un service cloud payant.

## 4. Contraintes de qualité

Les calculs d'argent utilisent `Decimal`. Les dates sont timezone-aware et normalisées en UTC. Les données externes sont datées et sourcées. Les tests par défaut sont hors ligne. Les fonctionnalités incomplètes doivent être signalées à l'utilisateur en français.

## 5. Critères généraux d'acceptation

Une fonctionnalité est considérée comme réalisée seulement si son code, ses tests, sa documentation, ses erreurs attendues et son statut sont présents. « Prévu », « présent dans l'arborescence » et « vérifié » sont des états différents.

## 6. État

Ce document décrit la cible. Au jalon M00, seuls le dépôt, la documentation et l'objet `Money` sont réalisés.
