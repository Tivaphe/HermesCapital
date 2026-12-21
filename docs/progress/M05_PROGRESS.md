# Progression M05 — valorisation et NAV

## Statut courant

M05 est clôturé sous `M05_COMPLETE_WITH_RESERVATIONS`. M03 reste `M03_COMPLETE_WITH_RESERVATIONS`, M04 reste `M04_COMPLETE_WITH_RESERVATIONS`. M06 reste interdit.

| Étape | Statut | Preuve |
|---|---|---|
| Autorisation propriétaire et revue initiale M04 | `DONE_WITH_RESERVATIONS` | contexte de session et matrice |
| Spécification M05 | `DONE` | `docs/milestones/M05-valuation.md` |
| Domaine Decimal immutable | `DONE` | `backend/src/hermes_capital/domain/valuation/` |
| Sélection prix/FX temporelle | `DONE` | tests scénarios missing/stale/future/inverse |
| NAV, résultats, allocations, liquidation hypothétique | `DONE` | tests financiers unitaires |
| Adaptateur M03 read-only | `DONE` | test intégration SQLite et counts inchangés |
| Migration `0004_valuation` | `DONE` | migration fraîche `0004_valuation`, deux tables |
| Snapshots et preuves minimales insert-only | `DONE` | test persistence/reopen/idempotence |
| CLI et contrats JSON | `DONE` | `capital valuation demo`, fixtures M05 |
| Revue qualité complète post-implémentation | `DONE` | suite, Ruff, format, mypy, compileall, CLI, doctor et migration observés |
| Décision M05 | `M05_COMPLETE_WITH_RESERVATIONS` | rapport final et arrêt après validation réelle |

## Décisions de frontière

- M03 reste l'autorité unique; l'adaptateur ne poste ni ne répare ;
- les observations sont synthétiques, offline et déterministes ;
- une valeur absente, une disponibilité inconnue, une devise sans FX ou une révision incohérente n'est jamais transformée en zéro/parité ;
- la migration M05 suit `0003_broker` sans réécriture historique ;
- les snapshots historiques ne sont pas écrasés ; un même request/snapshot idempotent doit produire exactement le même JSON ;
- aucun provider live, compte financier réel, fiscalité after-tax ou moteur de risque complet n'est ajouté.

## Validation finale observée

- domaine M05 ciblé : tests unitaires verts ;
- adapter M03 ciblé : test read-only vert ;
- persistence ciblée : test migration/snapshot/reopen vert ;
- mypy ciblé M05 vert ;
- Ruff ciblé M05 vert ;
- `capital valuation demo` multi-asset, missing-data et fx-loss exécutés avec sortie JSON ;
- la suite complète finale a produit `202 passed in 5.51s`; version `0.5.0.dev0`, configuration `VALID`, doctor `READY`, DB/ledger `READY` sur `0004_valuation`, `integrity=ok`, foreign keys observées actives ;
- `uv sync --locked` n'a pas été exécuté car `uv` n'est disponible ni dans le PATH ni dans `.venv/bin`.
