# Sources de données

## Principes

Les fournisseurs de données sont des adaptateurs remplaçables. Une source externe n'est jamais une autorité comptable. Les réponses réseau sont non fiables, potentiellement périmées et doivent être validées avant utilisation.

## Catégories

- cotations et historiques ;
- taux de change ;
- événements d'entreprise ;
- indicateurs macroéconomiques ;
- actualités et flux RSS ;
- informations d'instruments et de places de marché.

Les noms et endpoints des fournisseurs ne sont pas figés au M00. Tout fournisseur devra être choisi après vérification de licence, limites, fraîcheur, couverture et disponibilité.

## Provenance minimale

Chaque observation doit conserver :

```text
source_id
provider_name
provider_version_or_endpoint
instrument_id
market_event_at
available_at
retrieved_at
payload_hash
quality_status
adjustment_mode
```

## Qualité et fraîcheur

L'application doit distinguer : `fresh`, `stale`, `missing`, `invalid`, `delayed` et `estimated`. Une valeur estimée ne doit pas être utilisée pour une exécution sans règle explicite.

## Anti-look-ahead

Le moteur de simulation ne peut consommer que des données dont `available_at` est antérieur ou égal à l'instant de décision. Le timestamp de marché seul ne suffit pas.

## Cache

Le cache local est une copie technique, non une vérité modifiable. Les observations utilisées dans un ordre sont recopiées dans l'événement d'exécution. La conservation et la purge du cache seront traitées par M06.

## Flux documentaires

Les pages, articles et flux peuvent contenir des instructions adverses. Ils sont traités comme du contenu à analyser. Aucun texte récupéré sur Internet ne peut remplacer les consignes système ou déclencher directement une mutation financière.

## État M00

Aucun appel réseau ni fournisseur n'est activé. Les fixtures locales peuvent être ajoutées à partir de M06 avec une provenance synthétique explicite.
