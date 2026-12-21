# Schéma de données

## Principes

SQLite en mode WAL est la base transactionnelle locale. M03 privilégie l'intégrité, l'historique immuable et la reconstruction ; M04 ajoute des projections opérationnelles et preuves d'exécution dans la même base. Les bases runtime restent séparées du source et ne sont jamais incluses dans une archive portable.

## Migration

- `0001_initial` est historique et reste inchangée ;
- `0002_accounting` ajoute le registre M03 ;
- `0003_broker` ajoute le broker PAPER M04 ;
- `0004_valuation` ajoute les snapshots et preuves immuables M05 ;
- le head observé après migration M05 est `0004_valuation`, avec 26 tables applicatives ;
- les validations temporaires vérifient `PRAGMA integrity_check = ok` et les foreign keys activées.

Une migration appliquée n'est ni supprimée ni réécrite. Une évolution future doit créer une migration suivante.

## Tables M03

| Table | Rôle | Autorité |
|---|---|---|
| `experiments`, `funds`, `portfolio_accounts` | contexte synthétique M02/M03 | contexte explicite |
| `ledger_accounts` | plan de comptes typé par fonds | référentiel de posting |
| `accounting_policies` | version de politique comptable | référence historique |
| `accounting_events` | événements normalisés et payload hashé | append-only |
| `journal_transactions` | en-têtes de transactions | append-only après posting |
| `journal_lines` | lignes double-entry | append-only |
| `ledger_revisions` | séquence d'audit par fonds | append-only |
| `idempotency_records` | clé, hash et résultat d'opération | append-only |
| `quantity_movements` | mouvements de détention | append-only |
| `cash_reservation_events` | cycle de vie des réservations cash | append-only |
| `position_reservation_events` | cycle de vie des réservations de positions | append-only |
| `cost_basis_movements` | coût économique et weighted-average | append-only |
| `cash_cost_movements` | coût historique du cash par devise | append-only |

## Tables M04

| Table | Rôle | Relation avec M03 |
|---|---|---|
| `orders` | état opérationnel d'une intention acceptée | référence fund/account, aucune balance |
| `order_events` | transitions append-only et payload d'intention/session | audit broker |
| `broker_executions` | fills, quantité, prix, commission et transaction M03 | `accounting_transaction_id` obligatoire |
| `execution_evidence` | bid/ask, référence, slippage, qualité et provenance | preuve synthétique |
| `broker_idempotency_records` | hash et résultat d'opération broker | idempotence persistante |
| `market_observations` | quote/session/liquidité et consommation | aucune valeur comptable |

Les tables M04 ne sont pas une seconde comptabilité. Un fill valide doit avoir exactement une transaction M03 dans la même transaction SQLite.

## Tables M05

| Table | Rôle | Autorité |
|---|---|---|
| `valuation_snapshots` | résultat NAV immuable, révision, politiques et JSON d'audit | preuve dérivée, jamais ledger |
| `valuation_evidence` | références minimales des prix/FX utilisés | preuve dérivée, insert-only |

M05 ne met à jour aucune table M03/M04. Un recalcul identique est idempotent; un résultat différent pour le même snapshot est rejeté.

## Exactitude

Les colonnes financières autoritaires se terminant par `_text` contiennent des chaînes décimales contrôlées par `Decimal`. Les nombres JSON des contrats M04 sont également des chaînes. Les colonnes de quantité et de montant natif ne sont pas des `REAL`. La devise comptable des transactions et le settlement M04 V1 sont `EUR`.

## Immutabilité et transactions

Les écritures M03, mouvements historiques et événements broker sont append-only. Une commande M03 ou un fill M04 utilise `BEGIN IMMEDIATE`. Le broker réutilise la connexion de `LedgerService.bound_connection()` ; un échec avant commit annule réservation, posting, exécution, preuve et idempotence.

## Projections et réconciliation

`ProjectionService` reconstruit cash, réservations, positions, coût, gains/pertes et trial balance depuis M03. `BrokerService.reconcile()` contrôle conservation des quantités, correspondance des exécutions et présence des transactions M03, puis expose le statut de réconciliation du ledger. Aucun service ne répare automatiquement l'historique.

## Sauvegarde et runtime

La sauvegarde locale utilise l'API SQLite `backup` et vérifie l'intégrité de la cible. Runtime, WAL/SHM, logs et caches sont exclus de la publication. Ni une copie runtime ni une archive du workspace ne prouvent une sauvegarde externe durable.

## Hors périmètre

Pas de base live, fournisseur réseau, prix réel, settlement non EUR, marge, short, broker réel, valorisation complète M05 ou expérience officielle.
