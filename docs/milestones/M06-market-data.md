# M06 — Market Data Providers and Financial Data Pipeline

**Verdict final:** `M06_COMPLETE_WITH_RESERVATIONS`  
**Rapport:** [`docs/reports/M06_REPORT.md`](../reports/M06_REPORT.md)  
**M07:** non commencé et interdit

## Autorisation et frontière

M06 est explicitement autorisé par la demande propriétaire du 20 décembre 2026. `M07` reste interdit. La version de départ était `0.5.0-dev` / `0.5.0.dev0`; la cible après validation était `0.6.0-dev` / `0.6.0.dev0`, désormais appliquée.

Le code source et les identifiants restent en anglais; la documentation et les messages utilisateur restent en français UTF-8. Le développement est platform-independent, compatible Linux/WSL et ne présume aucun chemin Windows permanent. Windows natif est différé.

Les comptes, capitaux, positions, ordres et exécutions restent exclusivement fictifs. Aucun compte de courtage, authentification de trading, service permanent, abonnement payant, cloud obligatoire, Hermes Agent, Strata, M07, expérience officielle, publication, push, dépôt distant, commit automatique ou licence ne doit être créé.

Une sonde publique gratuite et limitée peut être tentée si l'environnement réseau le permet, sans compte ni clé, mais elle doit rester distincte des tests ordinaires et être documentée avec son résultat réel. Le réseau reste désactivé par défaut par `HC_ENABLE_NETWORK_PROVIDERS=false`.

## Point de départ contrôlé M06.0

Le dépôt de travail est une copie sans index Git exploitable: `git status` présente la copie comme entièrement non suivie, donc l'outil ne peut pas attribuer de modifications à un commit antérieur ni prouver une suppression historique. Aucune réinitialisation destructive ne sera utilisée.

Contrôles de référence observés avant modification fonctionnelle:

- Python `3.13.18` dans `.venv`;
- `uv` absent du PATH et de `.venv/bin`;
- `pytest` complet: `202 passed in 8.04s`;
- Ruff check: `All checks passed!`;
- Ruff format: `286 files already formatted`;
- mypy: `103 source files, no issues`;
- compileall: succès;
- version source/CLI après clôture: `0.6.0.dev0` / `0.6.0-dev`;
- configuration: `VALID`;
- doctor: `READY`;
- base runtime: `0004_valuation`, WAL, foreign keys et integrity `ok`;
- démos M03/M04/M05 exécutées et réussies;
- métadonnée installée de l'environnement editable: `hermes-capital 0.3.0.dev0`, incohérente avec `pyproject.toml`/lock et traitée comme un artefact d'environnement non réinstallé, sans réécriture manuelle du lock.

M03, M04 et M05 ne sont pas redémarrés. Toute anomalie financière critique démontrée doit être reproduite par un test et peut bloquer M06; aucune anomalie critique n'est constatée au contrôle initial.

## Objectif

Construire une autorité M06 des observations de marché externes et de leur provenance, sans devenir une autorité comptable ou transactionnelle. Le pipeline doit pouvoir identifier les instruments et listings, interroger des adaptateurs interchangeables, normaliser et valider les observations, les versionner, gérer leur temporalité, persister les révisions dans une base marché distincte, fonctionner hors ligne, planifier un rafraîchissement déterministe et fournir des observations admissibles à M05.

Le pipeline doit fonctionner sans LLM, Hermes, Strata, compte financier, API payante, cloud, navigateur personnel ou ordonnanceur permanent.

## Hiérarchie d'autorité

```mermaid
flowchart LR
  M02[M02 Financial Domain] --> M03[M03 Accounting Authority]
  M03 --> M04[M04 Paper Execution Authority]
  M03 --> M05[M05 Valuation Authority]
  DATA[M06 External Market Data Authority] --> M05
  DATA --> M04
  DATA -. aucune mutation .-> M03
  DATA -. aucune mutation .-> M04
```

M06 ne crée pas de capital, solde, position, exécution, coût historique ou transaction. M03 reste l'unique vérité comptable, M04 l'autorité des ordres PAPER et M05 l'autorité de la valeur du portefeuille.

## Architecture cible

Ajouter des modules cohérents avec l'arbre existant, sans doublon M02/M05:

- `domain/market_data/` : observations immuables, types, identités, mappings, provenance, temporalité, qualité, sessions, politiques;
- `services/market_data/` : acquisition, ingestion, normalisation, validation, sélection, refresh, réconciliation et requêtes;
- `providers/market/`, `providers/crypto/`, `providers/forex/`, `providers/calendars/` : adaptateurs derrière Protocols;
- `infrastructure/market_database/`, `market_repositories/`, `market_cache/`, transport HTTP contrôlé;
- `market_migrations/versions/` : chaîne indépendante pour `market.sqlite3`;
- `config/defaults/market_data.yaml` et, si nécessaire, `config/providers/`;
- CLI `capital market ...` sans serveur et sans réseau implicite.

SQLite local, WAL, foreign keys et migrations suffisent. Redis, Kafka, Docker obligatoire, PostgreSQL obligatoire, streaming complexe, microservices, base vectorielle et distribution sont hors périmètre.

## Modèle canonique

Prévoir des objets frozen et profondément immuables avec `Decimal`, timestamps conscients UTC et contrats JSON versionnés:

- `MarketDataProvider`, `ProviderCapabilities`, `ProviderInstrumentMapping`;
- `MarketObservation`, `PriceObservation`, `TradeObservation`, `QuoteObservation`, `OHLCVBar`, `FXRateObservation`;
- `MarketSession`, `TradingCalendar`, `MarketDataProvenance`, `MarketDataQuality`, `MarketDataIssue`;
- `MarketDataRequest`, `MarketDataResponse`, `MarketDataSelection`, `MarketDataEligibility`;
- `AcquisitionRun`, `IngestionResult`, `RefreshPlan`, `ProviderHealth`.

Types d'observation non interchangeables par défaut: `LAST_TRADE`, `BID`, `ASK`, `BID_ASK`, `MID`, `OPEN`, `HIGH`, `LOW`, `CLOSE`, `OFFICIAL_CLOSE`, `SETTLEMENT`, `REFERENCE_PRICE`, `FX_REFERENCE`, `OHLCV_BAR`.

Granularités explicites: `TICK`, `1_MINUTE`, `5_MINUTES`, `15_MINUTES`, `30_MINUTES`, `1_HOUR`, `4_HOURS`, `1_DAY`, `1_WEEK`, `1_MONTH`. Une bougie en formation ne devient pas une barre terminée.

## Identité et mapping

Réutiliser `FinancialInstrument`, `InstrumentListing`, `TradingVenue`, `QuoteUnit`, devises et classifications M02. Un ticker seul n'est jamais une identité suffisante. Un mapping conserve notamment instrument/listing, fournisseur, symbole, exchange, asset type, MIC, ISIN si disponible, devise/unité, timezone, validité temporelle, statut, source et date de vérification.

États recommandés: `UNVERIFIED`, `CANDIDATE`, `VERIFIED`, `AMBIGUOUS`, `CONFLICTED`, `EXPIRED`, `DISABLED`. Un mapping ambigu ou conflictuel est inutilisable pour une valorisation officielle ou une exécution. Ne jamais inventer ISIN, MIC, devise ou éligibilité.

Couvrir explicitement les listings multiples, symboles réutilisés, changements de ticker, ETF multi-devises/classe/couverture, certificats, BTC/EUR, BTC/USD, XBT/BTC, GBX et stablecoins non assimilés à USD.

## Fournisseurs et capacités

Définir des Protocols sans dépendre d'une bibliothèque externe. Capacités déclarées: actifs, places, intervalles, historique, bid/ask, last, volume, ajustements, précision temporelle, disponibilité, identification et authentification.

Cibles prioritaires:

- Yahoo Finance/yfinance pour actions/ETF: adaptateur isolé; sémantique `Open/High/Low/Close/Adj Close/Dividends/Stock Splits` documentée; aucune affirmation de précision décimale après passage float;
- Kraken Public API pour crypto: uniquement endpoints publics et aucune clé/solde/ordre;
- BCE comme référence FX, Frankfurter comme adaptateur secondaire si sémantique vérifiée;
- calendrier local vérifiable, par exemple `exchange_calendars` si disponible, sinon politique locale clairement qualifiée;
- fournisseur synthétique déterministe obligatoire pour tous les tests offline.

Si une dépendance externe n'est pas disponible ou si ses conditions/capacités ne peuvent pas être vérifiées, le résultat est `IMPLEMENTED_OFFLINE_VERIFIED` / `LIVE_NOT_VERIFIED`, jamais une capacité live inventée. Aucun abonnement, crédit ou compte ne sera créé.

Erreurs structurées minimales: `PROVIDER_UNAVAILABLE`, `NETWORK_DISABLED`, `NETWORK_TIMEOUT`, `RATE_LIMITED`, `INVALID_RESPONSE`, `UNSUPPORTED_INTERVAL`, `UNSUPPORTED_INSTRUMENT`, `UNKNOWN_SYMBOL`, `AMBIGUOUS_SYMBOL`, `EMPTY_RESPONSE`, `STALE_RESPONSE`, `FUTURE_TIMESTAMP`, `INVALID_CURRENCY`, `INVALID_QUOTE_UNIT`, `INVALID_ADJUSTMENT`, `SCHEMA_CHANGED`, `ACCESS_DENIED`, `TERMS_UNVERIFIED`.

## Temporalité et look-ahead

Conserver lorsqu'ils existent: `market_event_at`, période, date de référence, publication fournisseur, réception, ingestion, disponibilité système, révision reçue, cutoff de connaissance. Ne jamais fabriquer un timestamp absent.

Une observation n'est sélectionnable que si elle respecte `valuation_as_of`, `knowledge_cutoff`, la politique d'admissibilité, la qualité, la fraîcheur et le calendrier. Distinguer:

- `AS_KNOWN`: ce que le système avait effectivement reçu et validé;
- `ECONOMIC_RECONSTRUCTION`: reconstruction historique ultérieure, jamais présentée comme connaissance passée.

L'exemple obligatoire 16:05 événement, 16:20 publication, 16:21 réception, 16:21:02 validation doit rester inadmissible pour une décision jusqu'à sa disponibilité effective.

## Ajustements et corporate actions

Classifier `RAW_UNADJUSTED`, `SPLIT_ADJUSTED`, `DIVIDEND_ADJUSTED`, `TOTAL_RETURN_ADJUSTED`, `PROVIDER_ADJUSTED`, `UNKNOWN`, `NOT_APPLICABLE`. Conserver basis, facteur, date et métadonnées. Ne pas mélanger série ajustée, exécution brute, quantités et dividendes.

M06 peut détecter et mettre en quarantaine `CORPORATE_ACTION_SUSPECTED`, `CORPORATE_ACTION_UNRESOLVED`, `ADJUSTMENT_UNCERTAIN`, `REVIEW_REQUIRED`; il ne comptabilise ni dividende, split, fusion, scission, réinvestissement ou coût historique. Ces actions restent M07.

## Calendriers

Utiliser les fuseaux IANA et une source réellement disponible. Couvrir, si supporté et vérifié, XPAR, XAMS, XETR, XLON, NYSE/Nasdaq, Tokyo et crypto continu UTC. États: `UNKNOWN`, `CLOSED`, `PRE_MARKET`, `OPEN`, `BREAK`, `POST_MARKET`, `HALTED`, `SUSPENDED`.

Tester week-ends, jours fériés, séances raccourcies, interruptions, DST Europe/États-Unis, séances asiatiques, crypto continue et maintenance éventuelle. Un calendrier ne prouve pas l'absence de suspension. Distinguer âge chronologique, séance, fraîcheur économique et disponibilité.

## Normalisation, qualité et FX

Contrôles: prix/taux positifs, volume non négatif, `bid <= ask`, bornes OHLC, période valide, devise/unité/tick cohérents, doublons, ordre, désaccords et indices de split. Les variations importantes restent observables et ne sont pas remplacées par le prix précédent.

Séparer validité (`VALID`, `VALID_WITH_WARNINGS`, `SUSPECT`, `QUARANTINED`, `INVALID`, `UNAVAILABLE`), fraîcheur (`FRESH`, `AGING`, `STALE`, `UNKNOWN`) et éligibilités display/research/valuation/execution. Une donnée graphique peut être interdite à l'exécution.

Respecter `EUR/USD = 1.10`, `1100 USD = 1000 EUR`, sans parité implicite ni stablecoin/USD. Les cross-rates peuvent rester différés; s'ils sont implémentés, ils sont `DERIVED_CROSS_RATE` avec deux preuves temporellement compatibles.

## Persistance, cache et reprise

Créer `market.sqlite3` sous les chemins runtime existants, séparé de `capital.sqlite3`, avec chaîne `market_0001_initial` indépendante. Tables minimales à adapter: providers, capacités, mappings, observations, révisions, quotes, bars, FX, sessions, acquisitions, santé et issues.

Les nombres sont exacts, jamais `REAL`. Les réponses identiques sont idempotentes; corrections et conflits conservent l'ancienne valeur et leur révision. Un snapshot M05 ne dépend pas d'un cache temporaire.

Le cache consulte d'abord le local, déduplique, rafraîchit par périodes manquantes et distingue historique/récent. Les retries sont bornés, respectent `Retry-After`, backoff/jitter, circuit breaker et mode cache qualifié. Aucun scheduler permanent n'est créé. Fonctions déterministes attendues: `plan_refresh`, `refresh_due`, `refresh_instrument`, `refresh_portfolio`, `backfill_history`.

Après arrêt, veille ou réseau indisponible, le système expose `OFFLINE`, `CACHE_ONLY`, `STALE` ou `UNAVAILABLE`, reprend sans milliers de requêtes inutiles et ne prétend pas avoir connu une donnée pendant l'arrêt.

## Intégrations M05 et M04

M05 doit consommer une sélection figée d'observations normalisées avec IDs, révisions, politique et cutoff; aucun appel réseau n'est placé dans le moteur de valorisation. Les champs capturés comprennent `accounting_revision`, observations/révisions, dates, politiques et preuves.

M04 peut recevoir une observation qualifiée, mais son autorité finale d'exécution reste M04. Distinguer `DISPLAY_ONLY`, `RESEARCH_ONLY`, `VALUATION_ONLY`, `EXECUTION_CANDIDATE`, `EXECUTION_ELIGIBLE`. Une donnée EOD n'est jamais un flux intraday ni une garantie de fill. Une observation crypto sans temporalité/spread/liquidité ne devient pas exécutable par sa seule présence.

Le scénario de pipeline M06 → M05 doit reproduire NAV `10505 EUR`, résultat `505 EUR`, return `0.0505` sans injecter la NAV finale. Le scénario M06 → M04 → M03 → M05 est temporaire, synthétique, réconcilié et ne touche jamais l'expérience officielle.

## Configuration, sécurité et CLI

Ajouter `config/defaults/market_data.yaml` en conservant le verrou réseau global, avec réseau désactivé par défaut, stockage, retries, timeouts, qualité, historique, fournisseurs préférés et limitation de concurrence. Une activation locale ne contourne jamais `HC_ENABLE_NETWORK_PROVIDERS=false`.

Transport HTTPS contrôlé, endpoints allowlistés, tailles/réponses limitées, redirections contrôlées, refus destinations privées/métadonnées, aucune désérialisation dangereuse, aucun plugin distant. Ne jamais lire secrets, cookies, navigateur, conversations, portefeuille réel ou fichiers Hermes personnels; ne jamais transmettre positions, capital, stratégie ou intentions.

CLI prévue, sans effet réseau implicite: `capital market status`, `providers`, `capabilities`, `health`, `mappings`, `calendars`, `db status/upgrade`, `quality`, `issues`, `quote`, `history`, `fx`, `calendar`, `demo`, `reconcile`, `refresh --dry-run`. Les sondes `--live` sont séparées, volontaires, bornées et ne contournent pas le verrou global.

## Contrats, tests et performances

Créer les contrats JSON M06 pour observation, quote, bar, FX, statut fournisseur, qualité, session, sélection, acquisition et réconciliation. Les nombres restent des chaînes, les timestamps UTC, les inconnues `null`, les révisions et restrictions conservées.

Les tests ordinaires sont offline avec transport mocké, fixtures, horloges injectées, bases temporaires et fournisseurs synthétiques. Ajouter les groupes identité, OHLCV, look-ahead, FX, calendriers, fournisseurs, persistance, M05, M04, sécurité et régression M00–M05. Les tests live sont optionnels, marqués et exclus par défaut.

Mesurer sans inventer sur 10/50/100/500 instruments et historiques 30/250/1250 séances: ingestion, sélection, FX, valorisation, taille DB, mémoire si mesurable, SQL et N+1. Publier l'environnement réel et les limites.

## Critères de sortie

- `M06_COMPLETE`: capacités centrales et validations nécessaires réellement démontrées;
- `M06_COMPLETE_WITH_RESERVATIONS`: architecture et capacités centrales opérationnelles, avec limites explicites et non critiques;
- `M06_INCOMPLETE`: fonction essentielle ou preuve insuffisante;
- `M06_BLOCKED`: corruption, look-ahead, confusion devise, migration destructive, régression financière ou impossibilité de tests fondamentaux.

Après `docs/reports/M06_REPORT.md` et mise à jour de `PROJECT_STATE.md`, arrêter. Ne pas commencer M07.
