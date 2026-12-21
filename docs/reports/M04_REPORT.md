# Rapport final M04 — Broker simulé PAPER

## Décision

**`M04_COMPLETE_WITH_RESERVATIONS`**

M04 est techniquement et financièrement vérifié dans la copie Linux. Les réserves restantes concernent la validation Windows/PowerShell, le déploiement système et la sauvegarde externe, qui n'ont pas été exécutés et ne sont pas déclarés compatibles ou livrés.

M05 ne démarre pas.

## Identité et version

- date : 2026-12-20 ;
- M03 préalable : `M03_COMPLETE_WITH_RESERVATIONS` ;
- M04 : `M04_COMPLETE_WITH_RESERVATIONS` ;
- version appliquée : `0.4.0-dev` / `0.4.0.dev0` ;
- mode : `PAPER / SYNTHETIC / OFFLINE` ;
- settlement V1 : EUR ;
- aucune donnée live, broker réel, credential, compte bancaire, wallet, réseau financier ou expérience officielle.

## Fonctionnalités vérifiées

- broker interne dans la même base SQLite que M03 ;
- ordres `MARKET` et `LIMIT`, côtés `BUY` et `SELL` ;
- `DAY` lié à une session synthétique, `GTC` borné par la politique, `GTD` avec expiration explicite ;
- identité persistante, événements append-only, clés idempotentes hashées et replay après nouvelle instance ;
- réservations M03 cash/position, fills partiels avec liquidité synthétique, annulation et expiration ;
- sessions UTC avec timezone IANA, disponibilité, fraîcheur, marché ouvert/halted et absence de look-ahead ;
- bid/ask, spread, prix de référence, tick, slippage, commission et considérations `Decimal` exactes ;
- acquisition/disposition M03 appelée depuis la transaction broker via `bound_connection()` ;
- réconciliation des quantités/exécutions et présence des transactions M03 ;
- migration `0003_broker`, contrats JSON versionnés, diagrammes Mermaid et CLI demo isolée.

## Invariants M04

| Invariant | Résultat |
|---|---|
| un fill exécuté référence exactement une transaction M03 du même fonds | `VERIFIED` |
| `filled + remaining = requested` | `VERIFIED` |
| une réservation terminale est libérée/consommée | `VERIFIED` |
| une soumission concurrente identique crée une seule identité | `VERIFIED` |
| une panne injectée n'isole pas un posting ou une exécution partielle | `VERIFIED` |
| une observation future/stale/hors session ne fixe pas de prix historique | `VERIFIED` |
| annulation/expiration sont append-only et idempotentes | `VERIFIED` |
| restart recharge ordre, historique et idempotence | `VERIFIED` |
| prix, spread, slippage et commission ne passent pas par float | `VERIFIED` |
| une devise/settlement/liquidité non supporté est rejeté ou signalé | `VERIFIED` |
| M03 reste l'unique autorité de cash, positions, coûts et journal | `VERIFIED` |

## Tests et commandes observés

| Contrôle | Résultat |
|---|---|
| suite complète | `187 passed` |
| tests broker/orders/CLI ciblés | `23 passed` |
| Ruff | `All checks passed!` |
| format | `171 files already formatted` |
| mypy | `Success: no issues found in 86 source files` |
| compileall | `PASS` |
| migration temporaire | head/current `0003_broker`, 24 tables, integrity `ok`, foreign keys `True` |
| CLI `capital broker demo --json` | fill `FILLED`, brut `1250.00 EUR`, commission `1.250000 EUR`, broker `PASS`, ledger `PASS` |
| CLI version | `0.4.0.dev0` / `0.4.0-dev` |
| M03 ciblé hors test CLI M04 | `35 passed, 1 deselected` |

Les commandes ont été exécutées depuis `.venv/bin` dans Linux. `uv` n'était pas présent dans le PATH de cette reprise ; aucune réussite `uv run` n'est revendiquée ici.

## Autorité et sécurité

Les tables broker ne contiennent aucun solde, coût de revient, gain, journal ou mouvement financier parallèle. Un fill appelle M03 et partage sa transaction SQLite. Le LLM ne choisit pas le prix, ne poste pas d'écriture, ne modifie pas les réservations, les politiques ou l'historique. Les corrections restent compensatoires.

La démonstration crée une base temporaire supprimée à la fin. Aucun fonds runtime officiel n'est sélectionné. Les contrats déclarent `PAPER`, `synthetic`, les timestamps, la provenance et les chaînes décimales.

## Réserves

- Windows natif, PowerShell, verrouillage/permissions Windows : `NOT_TESTED` ;
- déploiement, services système, dépôt distant, publication et réception : non réalisés ;
- sauvegarde externe durable : non prouvée ;
- M05, fournisseurs live, API publique, dashboard, MCP et expérience officielle : hors périmètre.

## Arrêt

M04 est terminé avec réserves. Le projet s'arrête avant M05. Toute extension ultérieure nécessite une instruction propriétaire distincte.
