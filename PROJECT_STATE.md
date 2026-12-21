# État du projet

## Identité et décision de sortie

- **Nom :** Hermes Capital
- **Copie observée :** `/home/user/HermesCapital`
- **Cible Windows distincte :** `D:\HermesCapital` — non présente et non validée dans ce sandbox
- **Version actuelle :** `0.8.0-dev` (`0.8.0.dev0`)
- **Phase I Financial Core :** `ACCEPTED_WITH_RESERVATIONS` pour le périmètre synthétique/offline/PAPER
- **M03 :** `M03_COMPLETE_WITH_RESERVATIONS`
- **M04 :** `M04_COMPLETE_WITH_RESERVATIONS`
- **M05 :** `M05_COMPLETE_WITH_RESERVATIONS`
- **M06 :** `M06_COMPLETE_WITH_RESERVATIONS`
- **M06.1 :** `COMPLETE_WITH_RESERVATIONS`
- **M07.1 :** `COMPLETE_WITH_RESERVATIONS` — acceptance financière finale PASS, corporate actions synthétiques/offline
- **M08 AUTHORIZED :** `YES`
- **M08 STARTED :** `YES` — API HTTP locale livrée avec réserves documentées
- **M09 AUTHORIZED :** `YES` — autorisation propriétaire explicite le 21 décembre 2026
- **M09 STARTED :** `YES` — dashboard initial local, synthétique/PAPER et en lecture seule ; voir `docs/milestones/M09-frontend-initial.md`
- **Expérience officielle :** `NOT_STARTED`
- **Trading réel :** `DISABLED`

Aucun compte réel, credential, abonnement, service permanent, expérience officielle ou trading réel n'a été créé. Le dépôt est versionné par Git ; le dashboard M09 est en développement sur une branche de travail. Aucun runtime financier n'est migré ou provisionné automatiquement.

## Autorités et frontières

M03 reste l'unique autorité comptable. M04 reste l'autorité d'exécution PAPER. M05 reste read-only pour la valorisation. M06 reste l'autorité des observations et de leur provenance. M07.1 ne modifie pas directement les tables M03/M04/M05/M06 : les effets financiers passent par les commandes autorisées M03 dans une transaction partagée.

Le nouveau passage M05 expose les comptes de créances M03 `1410/1420/1430` dans `AccountingSnapshot.receivables`. Ces actifs sont distincts du cash settled/available et sont inclus une seule fois dans les gross assets/NAV.

## Acceptance financière finale

Preuve principale : `backend/tests/integration/financial/test_phase1_financial_acceptance.py`.

Le scénario transversal réel utilise deux bases temporaires migrées :

- `capital.sqlite3` → `0006_api_security` dans les fixtures de validation ; le runtime de développement observé reste volontairement à `0005_corporate_actions` jusqu'à migration explicite ;
- `market.sqlite3` → `market_0001_initial`.

Sous hypothèses synthétiques déclarées, il démontre :

- capital initial `10000 EUR`, sans apport externe additionnel ;
- acquisition M04 PAPER `10 × 100 EUR`, commission réelle `1 EUR` ;
- dividende M07 `20 EUR`, retenue `NONE_DECLARED=0`, créance M03 `20 EUR` ;
- NAV avant paiement `10019 EUR` avec créance, NAV après paiement identique ;
- split `2:1`, quantité `10 → 20`, coût historique total `1000 EUR` ;
- ordre M04 limite ouvert et réservation de position conservée autour du split ;
- vente M04 partielle `5 × 60 EUR`, commission `0.30 EUR` ;
- cash final `9318.70 EUR`, quantité `15`, coût `750 EUR`, valeur de marché `900 EUR` ;
- NAV finale `10218.70 EUR`, résultat économique `218.70 EUR` ;
- réconciliations M03/M04/M07 PASS et redémarrage sans seconde écriture/exécution/snapshot.

Le cas séparé reverse split `10 × 1/3` vérifie la fraction rationnelle, le CIL EUR explicite `40 EUR`, le coût restant `900 EUR` et la réconciliation.

## Contrats, fixtures et précontrôles

- `jsonschema>=4.23,<5` a été ajouté avec `uv add --dev`; `uv.lock` a été régénéré par `uv` et non modifié à la main.
- Les schémas M07 valident les fixtures positives, rejettent une fixture négative et valident la sortie CLI réelle `corporate-actions demo --json`.
- Le contrat M05 v1 exige maintenant `receivables` (nullable) ; la fixture `m05_valuation_result.json` est validée avec ce champ.
- Les retenues inconnues restent en revue ; FX absent/incompatible ne devient jamais parité ou zéro.
- Les précontrôles M06.1 repris couvrent causalité temporelle broker, sessions XNYS normales/écourtées, Yahoo raw/GBX/adjustment et calendrier FX inconnu.
- La qualification de `is_short` compare maintenant l'horaire observé au span régulier de la place ; une session XNYS normale de 6 h 30 n'est plus marquée écourtée.

## Documentation de sortie

- `docs/milestones/M08_API_HTTP.md` — périmètre, sécurité, routes, limites et démarrage ;
- `docs/reports/M08_API_VALIDATION.md` — preuves exécutées et réserves M08 ;
- `docs/contracts/openapi/v1.json` — contrat OpenAPI reproductible ;
- `docs/reports/PHASE_1_FINANCIAL_ACCEPTANCE.md` — rapport final d'acceptance ;
- `docs/progress/M07.1_FINAL_ACCEPTANCE_PROGRESS.md` — progression et commandes ;
- `docs/PHASE_1_CAPABILITIES.md` — matrice de capacités et limites ;
- `backend/tests/integration/financial/test_phase1_financial_acceptance.py` — test transversal ;
- `CHANGELOG.md`, `README.md`, `ROADMAP.md` — version et décision synchronisées.

## Contrôles finaux

Les résultats de la dernière passe réelle sont :

| Contrôle | Résultat |
|---|---|
| `uv lock --check` | `PASS` |
| `uv sync --locked` | `PASS` |
| test Phase I ciblé | PASS |
| test M07 ciblé | PASS |
| test M06.1 ciblé | PASS |
| test HTTP M08 ciblé | `8 passed` + contrat OpenAPI `1 passed` |
| suite complète | `252 passed` |
| Ruff check / format | PASS |
| mypy API, CLI et façade | PASS |
| OpenAPI / CLI / demo | PASS ; aucun token dans le contrat ou la demo |
| serveur réel | PASS sur `127.0.0.1:8766`; liveness `200`, readiness pré-migration `503` |
| réseau financier | désactivé pour la demo et les tests |

## Décision actuelle

M09 a reçu l'autorisation propriétaire le 21 décembre 2026. Le travail actif est limité au tableau de bord initial en lecture seule, offline-first, utilisant l'API M08 et des valeurs de démonstration explicitement fictives ; voir `docs/milestones/M09-frontend-initial.md`. La clôture M09 reste conditionnée à la validation navigateur et aux contrôles frontend. Ne pas commencer M10+, MCP, Hermes Agent, Strata, une expérience officielle, un compte réel ou le trading réel sans nouvelle autorisation explicite.
