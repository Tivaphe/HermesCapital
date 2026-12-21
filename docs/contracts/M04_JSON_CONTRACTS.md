# Contrats JSON M04

## Statut

Contrats versionnés pour le broker interne `PAPER`, offline et synthétique. Ils ne constituent pas une API réseau et ne portent ni credential, ni ordre réel, ni prix réel.

Les nombres financiers et les quantités sont toujours des chaînes JSON. Les timestamps sont timezone-aware et sérialisés en UTC avec `Z`. `null` signifie inconnu ou non applicable ; il ne vaut jamais zéro.

## Fichiers

| Contrat | Schéma | Exemple |
|---|---|---|
| soumission d'ordre | `m04_order_submission.schema.json` | `fixtures/contracts/m04_order_submission.json` |
| observation de marché | `m04_market_observation.schema.json` | `fixtures/contracts/m04_market_observation.json` |
| événement d'exécution | `m04_execution_event.schema.json` | `fixtures/contracts/m04_execution_event.json` |

## Règles de sécurité

- `mode` doit être `PAPER` ;
- `settlement_currency` est `EUR` dans M04 V1 ;
- `source` d'une observation doit identifier une fixture synthétique ;
- une observation future, stale, invalide, sans prix exécutable ou hors session est refusée ou maintenue en attente ;
- `accounting_transaction_id` référence une transaction M03 existante ; le contrat ne crée aucun ledger parallèle ;
- les clés d'idempotence sont persistées et liées au hash canonique du payload ;
- une évolution incompatible crée `v2` et un test de compatibilité, elle ne réécrit pas `v1`.
