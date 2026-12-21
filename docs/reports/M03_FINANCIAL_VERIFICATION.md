# Matrice de vérification financière M03

- **Date :** 2026-12-20
- **Copie vérifiée :** `/home/user/HermesCapital`
- **Décision :** `M03_COMPLETE_WITH_RESERVATIONS`
- **Version au moment de la vérification :** `0.3.0-dev` / `0.3.0.dev0`
- **Périmètre :** ledger M03, domaine comptable, réservations, replay, réconciliation, sauvegarde locale et démonstration synthétique

## Légende

| Statut | Sens |
|---|---|
| `VERIFIED` | implémenté et vérifié par une preuve observée dans cette copie |
| `IMPLEMENTED_NOT_VERIFIED` | code/documentation présents, mais la cible ou le scénario demandé n'a pas été exécuté |
| `PARTIAL` | une partie de la propriété est démontrée, une autre reste non prouvée |
| `NOT_IMPLEMENTED` | hors périmètre ou non fourni |
| `FAILED` | contrôle exécuté et échoué, non acceptable pour une clôture |

## Invariants financiers critiques

| Invariant / contrôle | Statut | Preuve observée |
|---|---|---|
| Toute transaction M03 possède au moins deux lignes et équilibre débits/crédits EUR | `VERIFIED` | `backend/tests/unit/accounting`, scénarios ledger, trial balance |
| Les montants et quantités autoritaires restent exacts en `Decimal`/texte | `VERIFIED` | scénarios exacts, Money/Quantity, migration et replay |
| La devise comptable est EUR et les FX non-EUR exigent montant comptable + observation explicites | `VERIFIED` | `test_fx_conversion_records_native_amounts_and_historical_cost`, tests de frontière |
| Capital initial unique, autorisé et idempotent | `VERIFIED` | `test_initial_capital_is_unique_and_authorized`, tests security |
| Cash/positions/réservations ne passent jamais sous zéro ni au-delà du disponible | `VERIFIED` | `test_cash_reservation_is_persistent_and_consumed_by_acquisition`, réservations edge cases |
| Acquisition/disposition conserve quantité, coût weighted-average et gains/pertes | `VERIFIED` | `test_acquisition_disposal_and_trial_balance_are_exact`, tests de coût |
| Position fermée ne conserve pas de résidu de coût | `VERIFIED` | `test_replay_is_deterministic_and_cost_basis_has_no_residual` |
| Idempotence persistante et conflit de payload rejeté | `VERIFIED` | `test_idempotency_is_persistent_and_conflicts_are_rejected`, concurrence |
| Échec injecté avant commit ne laisse aucun effet partiel | `VERIFIED` | `test_failure_injection_rolls_back_all_journal_side_effects` |
| Posting concurrent identique sérialisé | `VERIFIED` | `test_concurrent_duplicate_posting_is_serialized_and_idempotent` |
| Historique append-only ; correction seulement par reversal compensatoire | `VERIFIED` | tests security et reversal |
| Replay déterministe, bornable, trial balance et réconciliation read-only | `VERIFIED` | tests regression/integration et demo CLI |
| Backup/restauration locale conserve intégrité et projection | `VERIFIED` | `test_backup_and_restore_rebuild_the_same_projection` |
| Aucun service financier parallèle à M03 | `VERIFIED` | frontière service, tests security, démonstration et revue du broker |

## Contrôles techniques et opératoires

| Contrôle | Statut | Preuve / réserve |
|---|---|---|
| Migration historique `0001_initial` non réécrite ; `0002_accounting` conservée | `VERIFIED` | migration et tests intégration |
| Migration head de la copie après M04 | `VERIFIED` | `0003_broker`, 24 tables, foreign keys actives, integrity `ok` |
| Suite ciblée M03 | `VERIFIED` | `35 passed` |
| Démonstration réelle isolée | `VERIFIED` | `capital ledger demo --json`, revision 5, réconciliation `PASS` |
| Archive M03 historique et checksum compagnon | `VERIFIED` | `sha256sum -c` et `unzip -tq` réussis |
| Linux/Python 3.13/SQLite observés | `VERIFIED` | environnement de la copie et contrôles locaux |
| Développement depuis un autre chemin avec `pathlib` | `PARTIAL` | préparé/documenté, revalidation multi-plateforme non exécutée |
| Windows natif, PowerShell et verrouillage Windows | `IMPLEMENTED_NOT_VERIFIED` | outils Windows absents de ce sandbox |
| Sauvegarde externe durable et réception propriétaire | `PARTIAL` | aucune preuve hors workspace ; non prétendue |
| Valorisation complète M05 et services ultérieurs | `NOT_IMPLEMENTED` | hors périmètre et M05 non autorisé |
| Contrôle final échoué | aucun `FAILED` | les échecs intermédiaires de fixtures/attentes ont été corrigés puis retestés |

## Commandes sources de preuve

```text
.venv/bin/pytest -q backend/tests/unit/accounting backend/tests/financial/accounting \
  backend/tests/integration/accounting backend/tests/security/accounting \
  backend/tests/regression/accounting backend/tests/integration/test_database.py \
  backend/tests/integration/test_cli_database.py backend/tests/unit/test_cli.py \
  -k 'not broker_demo'
# 35 passed, 1 deselected

.venv/bin/capital ledger demo --json
# DEMO / SYNTHETIC / OFFLINE ; revision 5 ; PASS

sha256sum -c HermesCapital-M03-source.zip.sha256
# OK
unzip -tq HermesCapital-M03-source.zip
# OK
```

## Décision

La preuve Linux couvre les invariants critiques et justifie `M03_COMPLETE_WITH_RESERVATIONS`. Les réserves de plateforme et de préservation externe ne sont pas transformées en compatibilité ou livraison déclarée. M04 a été validé séparément; M05 est couvert par son propre rapport et n'altère pas les conclusions M03.
