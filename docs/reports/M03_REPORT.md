# Rapport final M03 — Ledger financier double-entry

## Décision

**`M03_COMPLETE_WITH_RESERVATIONS`**

La décision est fondée sur la matrice financière et les invariants critiques vérifiés dans la copie Linux `/home/user/HermesCapital`. M03 est clôturé avec réserves : Windows natif/PowerShell, verrouillage Windows, sauvegarde externe durable et réception par le propriétaire n'ont pas été exécutés ou prouvés.

M04 a été autorisé après cette décision et est documenté séparément. M05 a ensuite reçu une autorisation distincte et fait l'objet de `docs/reports/M05_REPORT.md`.

## Identité et version

- date : 2026-12-20 ;
- M02 : `M02_COMPLETE_WITH_RESERVATIONS` ;
- M03 : `M03_COMPLETE_WITH_RESERVATIONS` ;
- version pendant la clôture M03 : `0.3.0-dev` / `0.3.0.dev0` ;
- mode : opérations synthétiques, offline, EUR comptable ;
- aucun compte réel, broker réel, credential, réseau financier, donnée personnelle, fonds officiel ou commit automatique utilisé.

## Périmètre livré

M03 réutilise le domaine M02, `Money`, `Quantity`, les identifiants, l'horloge injectable, SQLAlchemy SQLite et Alembic. Il ajoute :

- plan de comptes typé et transactions double-entry équilibrées ;
- montants/quantités exacts en `Decimal`, texte SQLite et références natives/FX ;
- capital initial unique, autorisé et idempotent ;
- acquisitions, dispositions, commissions, crypto synthétique, FX et coût weighted-average ;
- réservations cash/positions, consommation, libération et expiration ;
- replay déterministe, projections reconstruites, trial balance et réconciliation read-only ;
- reversals compensatoires append-only ;
- sauvegarde/restauration locale via API SQLite ;
- CLI diagnostique et démonstration temporaire isolée.

Aucun posting SQL générique, ledger parallèle ou autorité de prix LLM n'est exposé.

## Invariants critiques vérifiés

- débits et crédits équilibrés par transaction et globalement ;
- cash, quantités, réservations et coûts conservés sans négatif silencieux ;
- coût résiduel nul après fermeture complète d'une position ;
- clés d'idempotence persistantes et conflits de payload rejetés ;
- rollback complet sous injection de panne ;
- concurrence SQLite identique sérialisée et rendue idempotente ;
- historique protégé contre update/delete et corrections par compensation ;
- replay reproductible et backup/restauration cohérents ;
- frontières cross-fund/account et autorisations contrôlées.

Les preuves détaillées sont dans [`M03_FINANCIAL_VERIFICATION.md`](M03_FINANCIAL_VERIFICATION.md).

## Résultats observés

| Contrôle | Résultat |
|---|---|
| tests M03 ciblés | `35 passed` |
| démonstration | `DEMO / SYNTHETIC / OFFLINE`, revision `5`, réconciliation `PASS` |
| archive historique M03 | checksum `OK`, archive testée `OK` |
| migration head de la copie après M04 | `0003_broker`, 24 tables, foreign keys actives, integrity `ok` |
| version pendant M03 | `0.3.0.dev0` / `0.3.0-dev` |

Les résultats sont ceux réellement observés dans Linux. Ils ne valent pas preuve Windows, production, distribution, backup externe ou réception.

## Archives et préservation

`HermesCapital-M03-source.zip` et `HermesCapital-M03-source.zip.sha256` sont conservés dans le workspace historique. Leur checksum et leur intégrité ZIP ont été vérifiés. Ils ne doivent pas être ajoutés à une future publication GitHub sans décision propriétaire ; `.gitignore` exclut désormais les archives générées.

## Sécurité et limites

Le travail est limité à `/home/user/HermesCapital`. Aucun service Windows, projet Hermes Agent/Strata, application externe, compte réel ou fournisseur live n'a été modifié. Aucun secret n'a été demandé ou créé. Les opérations restent synthétiques et PAPER. Les réserves de plateforme, durabilité et réception sont explicites et non sur-déclarées.

## Suite

M04 a ensuite été finalisé avec réserves sous `M04_COMPLETE_WITH_RESERVATIONS` ; voir `docs/reports/M04_REPORT.md`. M05 a été clôturé séparément sous `M05_COMPLETE_WITH_RESERVATIONS`; la version courante est `0.5.0-dev`.
