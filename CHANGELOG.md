# Changelog

## [0.8.0-dev] — M08 API HTTP locale — 2026-12-20

- Ajout de la factory FastAPI versionnée `v1`, du serveur `capital-core` et du défaut strict `127.0.0.1:8766`, sans migration, mutation financière, reload ou worker implicite au démarrage.
- Ajout de `/health/live`, readiness protégée par l'état technique, routes M03–M07.1 authentifiées et matrice de capacités honnête ; les opérations réelles, l'expérience officielle, les providers live et les capacités non prouvées restent bloqués.
- Ajout de bearer tokens opaques locaux, principals, rôles, permissions server-side et scopes fonds/comptes ; aucun token en clair n'est persisté ou placé dans OpenAPI.
- Ajout des enveloppes JSON financières, montants Decimal en chaînes, problèmes `application/problem+json`, request IDs, headers de sécurité, audit structuré et pagination bornée.
- Ajout de l'idempotence HTTP persistante, liée au principal/fonds/opération/clé, et de la migration explicite `0006_api_security` sans migration automatique au lancement.
- Ajout de la CLI `capital api`, du contrat `docs/contracts/openapi/v1.json`, de la demo offline HTTP traversante et des tests M08 d'isolation, redémarrage, concurrence logique et refus des entrées dangereuses.
- Version synchronisée `0.8.0-dev` / `0.8.0.dev0`. M09, frontend, MCP, Hermes Agent, Strata, compte réel, expérience officielle et trading réel restent interdits.

## [0.7.1-dev] — sortie de Phase I Financial Core — 2026-12-20

- Ajout de la `M07.1 FINAL FINANCIAL ACCEPTANCE` transversale sur deux SQLite isolées et migrées (`capital.sqlite3`, `market.sqlite3`) : acquisition M04, droit/créance/paiement M07/M03, valorisations M05/M06, split 2:1, ordre M04 ouvert/réservé, vente partielle, réconciliation et redémarrage idempotent.
- Preuve synthétique sans capital externe : cash final `9318.70 EUR`, quantité `15`, coût historique `750 EUR`, valeur de marché `900 EUR`, NAV `10218.70 EUR`, résultat économique `218.70 EUR`.
- Les créances M03 sont désormais exposées en actifs read-only M05 et ne sont pas comptées dans le cash disponible ni une seconde fois au paiement.
- Ajout de la validation JSON Schema `jsonschema` via `uv`, fixtures positives/négatives et validation de la sortie CLI M07 réelle.
- Correction de la qualification `is_short` des calendriers américains : une séance régulière de 6 h 30 n'est pas confondue avec une clôture anticipée.
- Synchronisation version `0.7.1-dev` / `0.7.1.dev0`. M08, l'expérience officielle et le trading réel restent interdits.

## [M07.1-dev] — corporate actions synthétiques — 2026-12-20

- Ajout du domaine et de la persistance append-only M07 : révisions, annulations, provenance, droits et paiements.
- Ajout de l'accrual/paiement de dividendes et distributions, retenues explicites, FX evidence, split/reverse split exact et cash-in-lieu contrôlé.
- Ajout de l'atomicité M03/M07, de la réconciliation, des contrats JSON, des fixtures, de la suite financière et de la CLI `capital corporate-actions`.
- Les actions complexes, crypto, données ambiguës et règles de withholding inconnues restent en revue; aucun réseau, compte ou trading réel n'est activé.

## [0.6.1-dev] — M06.1 vérification finale financière — 2026-12-20

- Ajout de `backend/tests/integration/financial/test_m061_financial_e2e.py`, intégration autonome M06 → M04 → M03 → M06 → M05 sur `capital.sqlite3` et `market.sqlite3` temporaires et migrés.
- Preuve des résultats réels PAPER : réservation, fill, quantité, prix, commission, cash, coût historique, position, NAV, résultat économique, rendement, réconciliations, idempotence et redémarrage.
- Preuve des frontières : M04 modifie normalement M03 ; M06 et M05 ne postent ni solde ni transaction M03.
- Preuve AS_KNOWN `16:21:02Z`, correction `100 EUR → 102 EUR` et conservation d'un snapshot M05 historique immuable.
- Matrice réelle des calendriers XPAR, XAMS, XETR, XLON, XNYS, XNAS, XTKS et crypto ; source `exchange_calendars` explicitement non officielle.
- Sondes publiques one-shot temporaires Kraken, Frankfurter, BCE et Yahoo via les vrais adaptateurs : techniquement appelées, mais `LIVE_ATTEMPTED_NOT_VERIFIED`, sans credentials ni réponses brutes conservées.
- Synchronisation de la version de développement vers `0.6.1-dev` / `0.6.1.dev0`; M07, expérience officielle et trading réel restent interdits.

## [0.6.0-dev] — M06.1 readiness opérationnelle — 2026-12-20

- Complétion offline vérifiable des adaptateurs Yahoo actions/ETF, Kraken public, BCE SDMX et Frankfurter: construction HTTPS, parsing, erreurs métier HTTP 200, normalisation, devises/unités et observation canonique.
- Ajout d'un transport HTTPS allowlisté, injectable et borné avec timeout, taille, redirections, retries, backoff/jitter, `Retry-After`, rate limiting, déduplication et circuit breaker.
- Branchement du cache de réponses à l'acquisition avec fallback `CACHE_ONLY`, TTL, hash et issues explicites; les anciennes observations restent append-only.
- Ajout des frontières temporelles `provider_published_at` et `system_available_at` sans invention de publication; `AS_KNOWN`/`ECONOMIC_RECONSTRUCTION` restent séparés.
- Ajout de `exchange-calendars` verrouillé, qualification library/local/synthetic et refus d'utiliser un calendrier approximatif pour autoriser le broker.
- Ajout des scénarios CLI M06.1 `stale-data`, `provider-correction`, `broker-integration` et de la sonde one-shot `market probe` verrouillée.
- Version conservée `0.6.0-dev`/`0.6.0.dev0`; M07, expérience officielle et trading réel restent interdits.

## [0.6.0-dev] — M06 données de marché — 2026-12-20

- Ajout du domaine canonique immutable M06 pour observations scalaires, quotes, trades, barres OHLCV et FX.
- Ajout de la provenance complète, temporalité, cutoff `AS_KNOWN`/`ECONOMIC_RECONSTRUCTION`, qualité par scope et sessions.
- Ajout des identités instrument/listing et mappings fournisseurs versionnés, sans identité ticker-only.
- Ajout des Protocols de providers, provider synthétique offline vérifié et adaptateurs publics Yahoo Finance, Kraken, BCE et Frankfurter explicitement `LIVE_NOT_VERIFIED`.
- Ajout de `market.sqlite3`, migration indépendante `market_0001_initial`, révisions insert-only, issues, acquisitions, cache et réconciliation.
- Ajout de la normalisation, détection future/stale/ambiguë/incompatible, refresh déterministe, reprise offline et erreurs structurées.
- Ajout de l'adaptateur read-only M06→M05 et de la qualification contrôlée M06→M04 sans modification du broker.
- Ajout de `capital market ...`, contrats JSON M06, fixtures, calendriers locaux qualifiés et mesures de performance synthétiques exécutées.
- Validation Linux/WSL uniquement; providers live vérifiés, calendriers officiels, corporate actions, M07, trading réel, Windows natif et durabilité externe restent hors périmètre.

La version est une cible de développement non stable; M07 n'est pas commencé.

## [0.5.0-dev] — M05 valorisation et NAV — 2026-12-20

- Ajout du domaine de valorisation immutable et indépendant de SQLAlchemy.
- Ajout des requêtes/snapshots immuables, révisions M03 cohérentes et timestamps UTC injectés.
- Ajout de la sélection déterministe de prix/FX, GBX/GBP, crypto fractionnelle, qualité, fraîcheur et inconnues explicites.
- Ajout du cash settled/réservé/disponible, NAV, résultats réalisés/non réalisés, rendement simple, allocations et liquidation hypothétique.
- Ajout de l'adaptateur M03 read-only; M03 reste l'autorité comptable unique et M04 n'est pas modifié.
- Ajout de la migration `0004_valuation`, des snapshots historiques et des preuves prix/FX insert-only.
- Ajout de `capital valuation demo`, `valuation reconcile`, contrats JSON M05 et fixture multi-actifs synthétique.
- Ajout de la matrice de capacités, documentation NAV/FX/qualité/allocation/réconciliation et ADR-018.
- Validation Linux/WSL uniquement; Windows natif et durabilité externe restent des réserves.

La version était une cible de développement non stable; M06 n'était pas autorisé au moment de cette entrée.

## [0.4.0-dev] — M04 broker PAPER — 2026-12-20

- Clôture M03 sous `M03_COMPLETE_WITH_RESERVATIONS` après matrice financière et invariants critiques.
- Ajout du broker interne offline `PAPER` sans ledger financier parallèle.
- Ajout des ordres MARKET/LIMIT, BUY/SELL, DAY/GTC/GTD, réservations M03 et idempotence persistante.
- Ajout des événements append-only, fills partiels, liquidité synthétique, annulation, expiration et reprise.
- Ajout des sessions synthétiques, contrôles temporels, absence de look-ahead, bid/ask, spread, slippage et commissions Decimal.
- Ajout de la migration Alembic `0003_broker` et des réconciliations broker/ledger.
- Ajout des tests de concurrence, failure injection, restart, expiration, CLI demo et contrats JSON.
- Ajout de `docs/M04_BROKER.md`, `docs/milestones/M04-broker.md`, `docs/contracts/M04_JSON_CONTRACTS.md` et ADR-017.
- Préparation GitHub sans dépôt distant, authentification, push, commit automatique ou licence.

La version est une cible de développement non stable ; elle ne constitue pas une publication.

## [0.3.0-dev] — M03 terminé avec réserves — 2026-12-20

- Ajout du domaine comptable pur et du plan de comptes typé.
- Ajout du journal double-entry équilibré en EUR avec montants natifs et références FX.
- Ajout de la migration Alembic `0002_accounting` ; `0001_initial` reste inchangée.
- Ajout du capital initial synthétique unique, idempotent et autorisé.
- Ajout des réservations cash/positions persistantes et auditables.
- Ajout des acquisitions, dispositions, commissions, gains/pertes et coût weighted-average.
- Ajout des conversions FX explicites, coût historique et crypto synthétique contre fiat.
- Ajout des reversals compensatoires et de protections append-only SQLite.
- Ajout du replay, trial balance, réconciliation read-only et reconstruction bornée.
- Ajout des helpers de backup/restauration SQLite et du diagnostic `capital ledger`.
- Ajout de la démonstration synthétique isolée `capital ledger demo`.
- Ajout des tests M03 unitaires, financiers, intégration, sécurité, concurrence et régression.
- Ajout de `docs/ACCOUNTING.md`, du jalon/progress M03 et des ADR-013 à ADR-016.
- Aucun broker, ordre, prix de marché, fournisseur réseau, API, dashboard ou expérience officielle ajouté.

La version est une cible de développement non stable ; elle ne constitue pas une publication.

## [0.1.0-dev] — M02

- Ajout du domaine financier pur et indépendant des infrastructures.
- Consolidation de `Money` et ajout de précision Decimal contrôlée.
- Ajout des devises, registre, taux de change et unités de cotation.
- Ajout des quantités, pourcentages, taux, provenance et admissibilité temporelle.
- Ajout des instruments, listings, places, prix, éligibilité et métadonnées crypto.
- Ajout des comptes, cash, positions, fonds et expériences.
- Ajout des mandats, politiques de risque, ESG et coûts versionnés.
- Ajout d'un adaptateur de configuration vers un graphe de domaine draft.
- Ajout de fixtures synthétiques, contrats JSON et scénarios financiers.
- Ajout des ADR M02 sur précision, identité, mandats, stockage et provenance.
- Aucun ledger, broker, fournisseur réseau ou modèle ORM financier ajouté.

## [0.1.0-dev] — M01

- Ajout de la configuration applicative typée et validée.
- Ajout des environnements runtime development/test/experiment.
- Ajout des chemins isolés, horloge UTC, UUID et exceptions.
- Ajout du logging local structuré avec masquage.
- Ajout de SQLite WAL et d'Alembic.
- Ajout de la migration technique `0001_initial`.
- Ajout de la CLI `capital` et du diagnostic non destructif.
- Ajout de tests d'intégration SQLite et CLI.
- Génération de `uv.lock`.

## [0.1.0-dev] — M00

- Création du dépôt Hermes Capital.
- Création de l'arborescence modulaire cible.
- Ajout de la documentation de référence en français.
- Ajout de la configuration de fonds par défaut.
- Ajout du premier objet monétaire immuable et de ses tests.
- Aucun serveur, fournisseur externe, agent ou processus autonome activé.

Les changements futurs devront distinguer clairement code, configuration, données runtime et décisions architecturales.
