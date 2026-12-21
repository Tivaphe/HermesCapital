# M03 — Ledger financier double-entry

## Statut actuel

**M03_OPEN_WITH_VALIDATION_RESERVATIONS — preuves techniques observées ; M03 reste ouvert et n'est pas déclaré terminé.**

M02 reste clôturé sous `M02_COMPLETE_WITH_RESERVATIONS`. M03 est développé dans `/home/user/HermesCapital`, sans déplacer ni dupliquer ce projet et sans toucher au futur chemin Windows `D:\HermesCapital`.

## Objectif

Construire un registre financier double-entry persistant, déterministe, auditable et reconstructible pour des opérations synthétiques internes, en réutilisant le domaine M02 et l'infrastructure SQLite/Alembic existante.

## Inclus

- plan de comptes typé par fonds ;
- transactions, lignes positives, équilibre EUR et références historiques ;
- montants natifs, quantités, devises et références FX ;
- migration Alembic `0002_accounting` sans modification de `0001_initial` ;
- capital initial unique et explicitement autorisé ;
- idempotence persistante, exécutions dupliquées et conflits de payload ;
- atomicité, rollback et injection de panne ;
- cash, quantités et réservations persistants et auditables ;
- acquisitions, dispositions, commissions et gains/pertes réalisés ;
- coût économique weighted-average sans résidu à la clôture ;
- crypto synthétique contre fiat ;
- conversions FX explicites et coût historique ;
- reversals compensatoires append-only ;
- replay, projections reconstruites, trial balance et réconciliation en lecture seule ;
- sauvegarde/restauration SQLite locale ;
- CLI diagnostique et démonstration synthétique isolée ;
- scénarios financiers, tests unitaires, intégration, sécurité, concurrence, propriétés et régression.

## Exclusions M03

Pas de broker dans l'autorité M03, matching, fournisseur réseau, valorisation complète M05, fiscalité complète M11, API, dashboard, MCP, Hermes, Strata, mémoire d'agent, stratégie, benchmark, session automatisée ou expérience officielle. M04 peut être démarré seulement après la décision de validation financière M03 ; il ne peut pas créer une seconde comptabilité.

## Invariants de sortie

1. Le domaine comptable pur n'importe aucune infrastructure.
2. Toutes les transactions postées sont équilibrées en EUR.
3. Les valeurs financières autoritaires restent exactes en `Decimal`/texte.
4. Les postings sont append-only et les corrections sont compensatoires.
5. Une commande répétée avec le même payload est idempotente.
6. Un échec avant commit ne laisse aucun effet partiel.
7. Le replay donne le même état à partir de la même histoire.
8. Une projection ne devient jamais l'autorité de stockage.
9. Aucun diagnostic ne lance le fonds officiel.
10. Les résultats Windows, la durabilité externe et la réception d'archive ne sont pas inventés.

## Artefacts

- code : `backend/src/hermes_capital/domain/accounting/`, `services/accounting/`, repository et migration ;
- tests : `backend/tests/{unit,financial,integration,security,regression}/**/accounting/` ;
- fixture : `fixtures/accounting/m03_synthetic_scenario.json` ;
- documentation : `docs/ACCOUNTING.md`, ADR-013 à ADR-016 ;
- progression : `docs/progress/M03_PROGRESS.md` ;
- rapport de validation en cours : `docs/reports/M03_REPORT.md` ; il ne vaut pas déclaration de fin.

## Critère de clôture

M03 ne peut être déclaré qu'après la suite complète, Ruff, formatage, mypy, compilation/import checks, validation de la migration et de l'intégrité, démonstration synthétique, vérification des invariants financiers, matrice de vérification, rapport final et mise à jour cohérente de l'état/version. Toute validation Windows ou livraison externe reste marquée non prouvée si elle n'a pas été exécutée. La clôture peut être `M03_COMPLETE_WITH_RESERVATIONS` lorsque seules ces réserves de plateforme/préservation persistent.
