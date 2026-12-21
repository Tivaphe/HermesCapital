# M07 — Précontrôles M07.0

**Date d’exécution :** 2026-12-20 (UTC, Europe/Paris)  
**Dépôt :** `/home/user/HermesCapital`  
**Périmètre :** lecture du dépôt et contrôles avant implémentation M07. Aucun code M07 n’était encore ajouté au moment de ces contrôles.

## Décision de départ

M07 peut commencer sur la base de l’autorisation explicite reçue. M03 reste l’autorité comptable, M04 l’autorité PAPER d’exécution, M05 l’autorité de valorisation et M06 l’autorité des observations. M07 ajoutera une autorité séparée pour les droits et opérations sur titres, sans écriture directe dans les tables M03/M04 et sans reconstruction de M03 à M06.

## Matrice exécutée

| Contrôle | Commande / périmètre | Résultat observé | Décision |
|---|---|---:|---|
| Suite complète héritée | `.venv/bin/python -m pytest -q` | `231 passed in 10.84s` | PASS |
| Suite financière critique et chronologie | `pytest` sur `test_m061_financial_e2e.py`, broker PAPER, market data, orders, valuation | `44 passed in 2.08s` | PASS |
| Environnement verrouillé | `UV_PROJECT_ENVIRONMENT=/tmp/hermes-m061-clean2 uv sync --locked` puis pytest | synchronisation PASS; suite verrouillée déjà validée `231 passed` | PASS |
| Lock | `/tmp/hermes-m061-tools/bin/uv lock --check` | PASS | PASS |
| Ruff | `ruff check .` | `All checks passed` | PASS |
| Format | `ruff format --check .` | `334 files already formatted` | PASS |
| Typage | `mypy backend/src` | aucune erreur dans 132 fichiers | PASS |
| Bytecode | `compileall backend/src backend/tests backend/migrations` | `compileall=PASS` | PASS |
| Contrats existants | lecture JSON des contrats M04–M06 | `schemas_json_parse_ok=9` | PASS syntaxique; validation JSON Schema à rejouer avec dépendance disponible |
| Version source/CLI | `capital version --json` | `0.6.1.dev0` / `0.6.1-dev` | état de référence |
| Configuration / réseau | `capital config validate --json`, `capital doctor --json` | configuration `VALID`, réseau `DISABLED`, agent `DISABLED` | PASS |
| Base capital | `capital db status --json` | intégrité SQLite `ok`, `0004_valuation` = head | PASS |
| Base market | `capital market db status --json` | intégrité SQLite `ok`, `market_0001_initial` = head | PASS |
| Démonstrations offline | `ledger demo`, `broker demo`, `valuation demo`, `market demo` | résultats synthétiques observés; réconciliations héritées PASS | PASS de non-régression |

Une tentative de commande ciblant le répertoire inexistant `backend/tests/unit/providers` a été rejetée par pytest (`no tests ran`, code 4). Elle ne constitue pas un échec fonctionnel : le périmètre provider existant est couvert par `backend/tests/unit/market_data` et les tests d’intégration correspondants. `jsonschema` n’est pas installé dans l’environnement `.venv`; le contrôle réalisé ici est donc syntaxique, pas une nouvelle qualification de métaschéma.

## Contrôles critiques examinés

### Temporalité M04/M06

- Les timestamps de marché et de provenance sont normalisés en UTC et imposent `available_at >= market_event_at`, `received_at >= available_at` lorsqu’il existe, `ingested_at >= received_at` et `system_available_at >= received_at`.
- La sélection M06 filtre l’instant économique par `valuation_as_of`, la disponibilité de l’information par `knowledge_cutoff` et rejette explicitement le look-ahead (`LOOK_AHEAD`) ou l’information non disponible à la coupure.
- M04 exige une observation admissible pour la décision, distingue l’instant de marché de `recorded_at` et refuse les événements futurs.
- M07 devra appliquer la même séparation : publication/annonce, dates économiques, disponibilité système et traitement comptable ne seront jamais interchangeables.

### Séances américaines

La qualification temporaire de la bibliothèque existante `exchange_calendars 4.13.4` a été exécutée dans l’environnement de contrôle M06.1 :

- `XNYS` / `XNAS`, 2026-01-02 : 14:30–21:00 UTC, séance complète ;
- `XNYS` / `XNAS`, 2026-11-27 : 14:30–18:00 UTC, clôture anticipée ;
- `XNYS` / `XNAS`, 2026-12-24 : 14:30–18:00 UTC, clôture anticipée ;
- `XPAR`, 2026-12-24 : 08:00–13:05 UTC, calendrier distinct ;
- `XTKS`, 2026-01-02 et 2026-12-31 : aucune séance observée dans la qualification.

Ces résultats qualifient l’adaptateur de calendrier utilisé hors réseau ; ils ne constituent pas une attestation officielle de place. M07 ne reconstruira pas une date d’ex-dividende à partir d’un simple jour civil si le calendrier ou la source de l’événement n’est pas démontré.

### Sémantique des prix ajustés

M06 porte explicitement `AdjustmentBasis` (`RAW_UNADJUSTED`, `SPLIT_ADJUSTED`, `DIVIDEND_ADJUSTED`, `TOTAL_RETURN_ADJUSTED`, `PROVIDER_ADJUSTED`, `UNKNOWN`). Les providers publics examinés produisent des observations raw non ajustées dans les scénarios hérités. Le service M06 ajoute une revue lorsque l’ajustement est inconnu et n’invente pas de correction.

Conséquence M07 :

1. les droits et montants de distribution seront calculés sur des positions et événements datés, pas sur une série de prix ajustés ambiguë ;
2. une série `DIVIDEND_ADJUSTED` ou `TOTAL_RETURN_ADJUSTED` ne pourra pas être utilisée comme preuve de paiement ;
3. un split M07 modifiera la quantité et conservera le coût historique total via une opération comptable dédiée ;
4. aucun prix de fraction ou cash-in-lieu ne sera déduit d’un prix adjusted ou d’une observation de marché sans preuve explicite.

## Risques et garde-fous M07.1

- **Révisions/annulations :** modèle append-only avec identité d’événement, version, hash de payload, provenance et statut de traitement ; une version ultérieure ne supprimera pas l’historique.
- **Droits historiques :** détermination à la date de détachement/enregistrement à partir des mouvements M03 rejoués ; une créance ne sera pas incluse dans cash disponible.
- **Comptabilité :** intégration uniquement par commandes/services autorisés de M03, dans la même transaction applicative quand cela est possible, sans accès SQL M07 aux tables M03.
- **FX :** taux, sens de paire, disponibilité, source et référence obligatoires ; pas de conversion implicite.
- **Fractions :** conservation de la quantité exacte ; le traitement contrôlé ou la revue est obligatoire si la fraction n’est pas réglée explicitement.
- **Événements complexes/crypto :** détection et revue uniquement ; aucune mutation automatique sans termes suffisants.
- **Reprise :** idempotence par clé et empreinte de commande, journal M07 append-only, réconciliation M07/M03 et test d’interruption.

## Conclusion M07.0

**Statut : `PASS_WITH_RESERVES` pour commencer l’implémentation.** Les contrôles hérités critiques sont PASS. Les réserves connues sont documentées : validation JSON Schema complète à exécuter dès que le validateur est disponible et qualification des calendriers limitée à la bibliothèque locale, sans affirmation officielle de marché.

La prochaine étape est l’implémentation M07.1 : domaine, persistance non destructive après `0004_valuation`, interfaces M03 autorisées, service de traitement, contrats, fixtures, tests et CLI.
