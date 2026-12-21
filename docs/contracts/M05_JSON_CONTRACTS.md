# Contrats JSON M05 — valorisation et NAV

## Statut et périmètre

Les contrats M05 sont des sorties locales, versionnées, synthétiques et offline. Ils ne constituent pas une API réseau et ne déclenchent ni ordre, ni exécution, ni écriture dans le ledger M03. Les fichiers sont `m05_valuation_query.schema.json` et `m05_valuation_result.schema.json`; les exemples correspondants se trouvent sous `fixtures/contracts/`.

## Règles

- `contract_version` vaut respectivement `m05.valuation-query.v1` ou `m05.valuation-result.v1` ;
- tous les montants et quantités financiers sont des chaînes décimales ;
- `receivables` expose les créances M03 comme un sous-total d'actifs distinct du cash ;
- un montant inconnu est `null`, jamais `0` ;
- les dates sont timezone-aware et sérialisées en UTC avec `Z` ;
- `valuation_as_of`, `knowledge_cutoff` et `generated_at` restent distincts ;
- la révision comptable, la politique, l'algorithme, les statuts, les issues et les références de preuves sont conservés ;
- `nav = null` et `completeness = PARTIAL` sont obligatoires lorsqu'une donnée indispensable manque ;
- une observation future ou non disponible à la cutoff ne peut pas apparaître comme valeur admissible ;
- les exemples sont isolés et ne représentent ni un portefeuille réel ni une performance historique.

## Compatibilité

Une modification incompatible crée une version `v2`. La version `v1` et ses fixtures ne sont pas réécrites rétroactivement.
