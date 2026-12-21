# Progression M03

## Mise à jour

2026-12-20 — décision de clôture dans `/home/user/HermesCapital`.

## Décision

**M03_COMPLETE_WITH_RESERVATIONS** — les invariants techniques et financiers sont vérifiés dans la copie Linux ; Windows/PowerShell, durabilité externe et réception d'archive restent non prouvés.

La matrice détaillée est `docs/reports/M03_FINANCIAL_VERIFICATION.md` et le rapport final est `docs/reports/M03_REPORT.md`. M04 a ensuite été autorisé et est suivi séparément.

## Avancement vérifié

| Domaine | État | Preuve |
|---|---|---|
| domaine comptable pur | `VERIFIED` | tests unitaires et absence d'import infrastructure |
| double-entry / trial balance | `VERIFIED` | scénarios financiers et réconciliation |
| Decimal/texte et devises | `VERIFIED` | round-trips, FX, crypto synthétique |
| réservations | `VERIFIED` | consommation, libération, expiration |
| acquisitions/dispositions | `VERIFIED` | commissions, weighted-average, gains/pertes |
| reversals append-only | `VERIFIED` | compensation et rejet des dépendances |
| atomicité/failure injection | `VERIFIED` | rollback complet |
| concurrence SQLite | `VERIFIED` | posting dupliqué sérialisé |
| replay/backup local | `VERIFIED` | projection et intégrité restaurées |
| migration head observé | `VERIFIED` | `0003_broker`, 24 tables, integrity `ok` |
| Windows natif/PowerShell | `IMPLEMENTED_NOT_VERIFIED` | outils absents dans ce sandbox |
| sauvegarde externe/réception | `PARTIAL` | checksum local vérifié, durabilité/réception non prouvées |
| M05 | `SUPERSEDED_BY_M05_PROGRESS` | l'état historique M03 est remplacé par `docs/progress/M05_PROGRESS.md` |
| échec final M03 | aucun | aucun contrôle final M03 en échec |

## Commandes M03 observées

```text
.venv/bin/pytest -q backend/tests/unit/accounting backend/tests/financial/accounting \
  backend/tests/integration/accounting backend/tests/security/accounting \
  backend/tests/regression/accounting backend/tests/integration/test_database.py \
  backend/tests/integration/test_cli_database.py backend/tests/unit/test_cli.py \
  -k 'not broker_demo'
35 passed, 1 deselected

.venv/bin/capital ledger demo --json
mode=DEMO / SYNTHETIC / OFFLINE
revision=5
reconciliation=PASS

sha256sum -c HermesCapital-M03-source.zip.sha256
OK
unzip -tq HermesCapital-M03-source.zip
OK
```

La base temporaire head observée après M04 est `0003_broker`, 24 tables, foreign keys actives et `PRAGMA integrity_check=ok`. Cela ne modifie pas le caractère historique de `0002_accounting`.

## Suite

M04 est maintenant `M04_COMPLETE_WITH_RESERVATIONS` selon `docs/reports/M04_REPORT.md`, avec ses propres tests de sessions, exécutions, reprise et réconciliation. M05 est suivi séparément dans `docs/progress/M05_PROGRESS.md` et clôturé sous réserves. Aucun dépôt distant, push, commit automatique ou publication n'est effectué.
