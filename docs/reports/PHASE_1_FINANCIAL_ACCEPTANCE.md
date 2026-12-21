# M07.1 FINAL FINANCIAL ACCEPTANCE — sortie de Phase I

**Date :** 2026-12-20  
**Version :** `0.7.1-dev` / `0.7.1.dev0`  
**Périmètre :** synthétique, offline, deux SQLite temporaires et migrées  
**Verdict :** `COMPLETE_WITH_RESERVATIONS`

## 1. Décision et frontières

Cette revue est une acceptance ciblée de sortie de Phase I Financial Core. Elle ne reconstruit pas M03–M07, ne crée pas d'architecture générale et ne démarre pas M08.

- M03 reste l'autorité comptable et reçoit les effets seulement par ses commandes autorisées.
- M04 reste l'autorité PAPER pour les ordres, fills et réservations.
- M05 calcule la valorisation en lecture seule.
- M06 fournit les observations, leur provenance et leur qualification.
- M07.1 possède les droits corporate actions, mais ne remplace aucune des autorités précédentes.
- Les tests ordinaires restent offline : aucun compte, credential, abonnement, service permanent, provider live, commit, push, expérience officielle ou trading réel n'a été créé.

## 2. Preuve transversale exécutée

Le scénario est `backend/tests/integration/financial/test_phase1_financial_acceptance.py::test_phase1_cross_module_financial_acceptance_and_restart`.

Les deux bases sont créées et migrées séparément :

- `capital.sqlite3` : Alembic `0005_corporate_actions` ;
- `market.sqlite3` : migration `market_0001_initial`.

Le scénario utilise effectivement `LedgerService`, `BrokerService`, `CorporateActionService`, `M03AccountingSnapshotAdapter`, `ValuationService`, `M05MarketDataAdapter`, `MarketDataService` et `ValuationSnapshotStore`.

### Chronologie observée

1. M03 poste le capital initial de `10000 EUR` une seule fois.
2. M06 fournit et sélectionne une observation PAPER admissible à `100 EUR`.
3. M04 soumet et remplit l'acquisition de `10` unités, avec réservation cash et commission réelle de la politique broker.
4. M07 annonce puis traite un dividende EUR au record date : créance M03, sans augmenter le cash disponible.
5. M05/M06 valorisent avant paiement.
6. M07 paie la créance par M03 ; la valorisation après paiement reste identique, ce qui prouve l'absence de double comptabilisation.
7. M07 applique le split `2:1` par le service M03 autorisé.
8. Une vente M04 limitée reste ouverte et réservée ; son prix limite pré-split n'est pas exécuté au prix post-split.
9. M05/M06 valorisent après le split avec prix économique divisé par deux.
10. M04 remplit une vente partielle de `5` unités à `60 EUR`.
11. M03, M04 et M07 réconcilient, puis les services sont recréés sur la base persistée et les appels répétés sont idempotents.

## 3. Hypothèses synthétiques déclarées et arithmétique

| Élément | Hypothèse / observation |
|---|---:|
| Capital initial, sans apport externe | `10000 EUR` |
| Acquisition M04 | `10 × 100 = 1000 EUR` |
| Commission acquisition M04 | `1.00 EUR` (`0.1 %`) |
| Cash après acquisition | `8999.00 EUR` |
| Dividende M07 avant split | `10 × 2 = 20 EUR` gross ; `NONE_DECLARED`, withholding `0` |
| Créance M03 avant paiement | `20 EUR` sur le compte `1410` |
| Paiement M07 | `20 EUR` ; créance soldée, cash `9019.00 EUR` |
| Split | `10 → 20`, coût total conservé à `1000 EUR` |
| Vente partielle M04 | `5 × 60 = 300 EUR` gross |
| Commission de vente M04 | `0.30 EUR` |
| Cash final | `10000 - 1000 - 1 + 20 + 300 - 0.30 = 9318.70 EUR` |
| Quantité finale détenue | `15` |
| Coût historique final | `750 EUR` (`1000 - 250` alloué à la vente) |
| Prix de valorisation final | `60 EUR` |
| Valeur de marché finale | `15 × 60 = 900 EUR` |
| NAV finale | `9318.70 + 900 + 0 - 0 = 10218.70 EUR` |
| Résultat économique | `10218.70 - 10000 = 218.70 EUR` |

Le premier calcul de cash est vérifié par les projections M03 et les détails M04 ; aucune valeur de cash, position, coût ou NAV n'est injectée dans le test.

### Contrôle spécifique de la créance

Avant paiement :

```text
cash settled       = 8999.00
market value       = 1000.00
receivable 1410    =   20.00
NAV                = 10019.00
```

Après paiement :

```text
cash settled       = 9019.00
market value       = 1000.00
receivable 1410    =    0.00
NAV                = 10019.00
```

`M03AccountingSnapshotAdapter` expose maintenant les créances M03 `1410/1420/1430` comme actifs distincts du cash. Elles ne sont pas incluses dans `cash_available` et le paiement ne les ajoute pas une seconde fois.

## 4. Splits, prix, quantités, réservations et coût

- Le split `2:1` vérifie `10 → 20`, prix économique `100 → 50`, coût total `1000 EUR` conservé.
- Une vente M04 limite `2` unités reste `OPEN` avec une réservation de position `2` ; elle n'est pas exécutée à `50 EUR` lorsque sa limite est `100 EUR`.
- Après le split, M05 valorise la quantité détenue totale, pas seulement la quantité disponible : `20 × 50 = 1000 EUR`, alors que `2` unités restent réservées.
- La vente M04 de `5` unités consomme sa réservation, alloue `250 EUR` de coût, laisse `15` unités et `750 EUR` de coût historique ; la réservation de l'ordre resté ouvert demeure `2`.
- Le cas séparé `10 × 1/3` est testé par `test_phase1_reverse_split_exact_fraction_and_cash_in_lieu` : quantité exacte Decimal documentée, quantité entière `3`, fraction CIL `1/3`, prix explicite `120 EUR`, CIL `40 EUR`, coût restant `900 EUR`, réconciliation PASS.
- Le calcul de coût CIL transmet un numérateur/dénominateur rationnel à la commande M03 ; les objets financiers restent en `Decimal`.

## 5. Retenues, FX et limites de traitement

- Une retenue `UNKNOWN` reste `REVIEW_REQUIRED` sans inventer zéro et sans écriture income.
- Une distribution USD, son paiement et un CIL USD exigent une `FxEvidence` explicite ; la paire, le taux, la disponibilité et la référence sont persistés.
- Une variation de change ne déclenche aucune conversion bancaire implicite : sans FX admissible, le traitement reste en revue ; avec FX, le montant comptable EUR est le montant explicitement converti par la preuve.
- Les scénarios M07 existants couvrent la distribution ETF USD, FX absent/incompatible, CIL étranger, retenue inconnue, fraction ambiguë, crypto et reprise atomique.
- Les actions complexes, les crypto corporate actions et les corrections d'une révision déjà comptabilisée restent contrôlées ou en revue.

## 6. Précontrôles M06.1 repris

Le test d'acceptance reprend les frontières suivantes, complétées par les tests M06.1 existants :

- causalité temporelle M06/M04 : disponibilité, événement de marché, enregistrement et observation future ne sont pas confondus ;
- une observation CLOSE ne devient pas une quote d'exécution ;
- calendrier américain `XNYS` normal du `2026-01-02` : `14:30–21:00 UTC`, `is_short=false` ;
- calendrier américain écourté du `2026-11-27` : `14:30–18:00 UTC`, `is_short=true` ;
- le calcul de `is_short` compare désormais la session observée au span régulier local de la place, au lieu de classer toute séance régulière de 6 h 30 comme écourtée ;
- le parseur Yahoo conserve `close` raw et `RAW_UNADJUSTED`, ne remplace pas silencieusement par `Adj Close`, et garde `GBp → GBX/MINOR` explicite ;
- les calendriers FX inconnus restent explicitement inconnus et ne justifient pas une conversion implicite.

Les providers publics restent offline/mockés dans cette acceptance. La bibliothèque de calendrier est une source reproductible locale, pas une attestation officielle de place.

## 7. Contrats JSON et CLI

`jsonschema>=4.23,<5` a été ajouté au groupe de développement par `uv add --dev`; `uv.lock` a été régénéré par `uv`, jamais édité manuellement.

Le test `test_phase1_jsonschema_positive_negative_and_real_cli_output` :

- vérifie le méta-schéma Draft 2020-12 des contrats M07 ;
- valide les trois actions positives de `fixtures/m07/corporate_actions.json` ;
- rejette `fixtures/m07/negative_corporate_action.json` ;
- valide les quatre résultats de `corporate-actions demo --json` (annonce, accrual, paiement, split) et sa réconciliation réelle ;
- conserve le statut CLI `M07 / SYNTHETIC / OFFLINE` et `reconciliation=PASS`.

Le schéma de résultat M07 accepte explicitement `ANNOUNCED`, statut réel de la sortie d'annonce CLI. Le contrat M05 exige maintenant `receivables` (nullable) dans la sortie v1 ; la fixture M05 correspondante est validée par `jsonschema`.

## 8. Contrôles finaux

Les contrôles finaux sont consignés dans `docs/progress/M07.1_FINAL_ACCEPTANCE_PROGRESS.md` et ont donné :

```text
uv lock --check                         PASS
uv sync --locked                        PASS
pytest -q                               243 passed in 8.61s
Ruff check                              All checks passed!
Ruff format --check                     240 files already formatted
mypy                                    Success: no issues found in 139 source files
compileall                              PASS
JSON Schema Draft 2020-12               12 documents PASS
capital config validate --json          VALID
capital doctor --json                   READY (offline, réseau désactivé)
capital db status --json                current/head 0005_corporate_actions
capital market db status --json         current/head market_0001_initial
```

Aucune commande de santé ne prouve un provider live, un calendrier officiel, Windows natif ou une capacité de production.

## 9. Réserves et verdict structuré

| Champ | Verdict |
|---|---|
| Phase I Financial Core | `ACCEPTED_WITH_RESERVATIONS` |
| M03 accounting authority | `PASS` |
| M04 PAPER execution/reservations | `PASS` sur scénario synthétique |
| M05 read-only valuation | `PASS` ; créances incluses une fois |
| M06 temporal/provenance boundary | `PASS` offline/mocké |
| M07.1 corporate actions | `PASS` sur support synthétique documenté |
| JSON Schema / CLI | `PASS` sémantique offline |
| providers/calendriers officiels | `NOT_VERIFIED` |
| Windows natif / PowerShell | `NOT_TESTED` |
| expérience officielle | `NOT_STARTED` |
| trading réel | `DISABLED` |
| `M08 AUTHORIZED` | `NO` |
| `M08 STARTED` | `NO` |

La sortie de ce rapport est la dernière étape de cette demande. Aucun travail M08, frontend, expérience officielle ou trading réel ne commence.
