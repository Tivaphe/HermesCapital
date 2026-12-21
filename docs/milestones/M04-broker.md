# M04 — Broker simulé PAPER

## Statut

M04 est `M04_COMPLETE_WITH_RESERVATIONS`. Il a été autorisé après `M03_COMPLETE_WITH_RESERVATIONS`, puis validé dans la copie Linux. Les réserves Windows/PowerShell, déploiement et sauvegarde externe restent non prouvées.

## Objectif

Fournir un broker interne, déterministe, offline et synthétique qui transforme une intention d'ordre en une ou plusieurs exécutions PAPER admissibles, tout en déléguant chaque mouvement financier au ledger M03.

## Inclus

- mode `PAPER` uniquement et données `synthetic.*` offline ;
- ordres `MARKET` et `LIMIT` ;
- côtés `BUY` et `SELL` ;
- `DAY`, `GTC` borné par une durée de politique et `GTD` explicite ;
- identités intention/ordre/exécution, idempotence persistante et hash canonique ;
- événements d'ordre append-only et relecture historique ;
- réservations cash/position M03 ;
- liquidité synthétique explicite, exécutions partielles, annulation et expiration ;
- sessions de marché, timezone IANA, `market_event_at`, `available_at`, qualité et absence de look-ahead ;
- bid/ask, spread, prix de référence, tick, slippage, commission et `Decimal` exacts ;
- intégration atomique avec `LedgerService` via sa connexion liée ;
- migration Alembic `0003_broker` ;
- réconciliation broker/ledger, CLI `capital broker demo --json`, contrats JSON et diagrammes Mermaid ;
- tests unitaires, financiers, intégration, concurrence, failure injection et restart/reprise.

## Autorité financière

Le broker ne possède aucun solde, coût de revient, résultat, journal ou mouvement SQL financier indépendant. M03 est la seule autorité pour cash, positions, réservations, coûts, commissions et écritures. Les tables broker ne sont que des projections opérationnelles et des preuves de décision/exécution ; elles référencent la transaction M03 créée dans la même transaction SQLite.

## Règles de refus explicite

- settlement non EUR V1, devise inconnue, instrument/listing inactif ou quantité non conforme : rejet ;
- market buy sans prix de réservation : rejet ;
- observation future, stale, invalid, non disponible, hors session, marché fermé/halted ou sans prix exécutable : attente/rejet avec `reason_code` ;
- liquidité explicite insuffisante : fill partiel ou attente `NO_SUPPORTED_LIQUIDITY` ;
- clé d'idempotence réutilisée avec payload différent : conflit ;
- ordre terminal, ordre expiré ou référence de contexte étrangère : refus.

## Critères de sortie

1. Migration head appliquée sur une base temporaire avec intégrité et foreign keys.
2. Suite complète verte, Ruff, format, mypy et compileall verts.
3. Chaque fill crée exactement une transaction M03 et la réconciliation ne signale ni orphan ni quantité divergente.
4. Une panne injectée avant la fin ne laisse ni exécution broker ni posting M03 partiel.
5. Deux soumissions concurrentes identiques produisent une seule identité et un replay idempotent.
6. Une nouvelle instance après restart recharge l'ordre, l'historique, l'idempotence et peut poursuivre l'exécution.
7. Une expiration réelle libère la réservation M03 et reste visible dans l'historique.
8. La démonstration CLI est isolée et retourne `PAPER / SYNTHETIC / OFFLINE` avec deux réconciliations `PASS`.
9. `M04_COMPLETE`, `M04_COMPLETE_WITH_RESERVATIONS` ou `M04_BLOCKED` est écrit explicitement dans `PROJECT_STATE.md` et le rapport M04.
10. Le bump `0.4.0-dev` / `0.4.0.dev0` n'est appliqué qu'après ces preuves.

## Exclusions

Pas de broker réel, réseau financier, données live, authentification, compte bancaire, wallet, settlement non supporté, marge, short, valorisation M05 dans le périmètre M04, API publique, dashboard, fournisseur ou expérience officielle. M05 est désormais un jalon séparé et clôturé sous réserves.
