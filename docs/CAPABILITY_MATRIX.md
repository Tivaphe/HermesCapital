# Matrice de capacités M05/M06/M07

> La sortie de Phase I Financial Core est documentée dans [`PHASE_1_CAPABILITIES.md`](PHASE_1_CAPABILITIES.md). Cette matrice conserve le détail historique M05/M06/M07.

Légende : `SUPPORTED_AND_VERIFIED` = implémenté et couvert par une validation observée ; `SUPPORTED_WITH_LIMITATIONS` = implémenté avec frontière explicite ; `PARTIAL` = seulement certains chemins ; `NOT_IMPLEMENTED` = absent ; `NOT_VERIFIED` = déclaré mais preuve live absente ; `DEFERRED` = hors périmètre.

| Capacité | Statut | Preuve / limite |
|---|---|---|
| Domaine de valorisation sans SQLAlchemy | `SUPPORTED_AND_VERIFIED` | `domain/valuation`, mypy et test d'import |
| Requête immutable, timestamps UTC injectés | `SUPPORTED_AND_VERIFIED` | tests unitaires query/snapshot |
| Projection M03 read-only, révision bornée | `SUPPORTED_AND_VERIFIED` | adaptateur et test SQLite read-only |
| Créances M03 `1410/1420/1430` dans M05 | `SUPPORTED_AND_VERIFIED` | `AccountingSnapshot.receivables`, incluses une seule fois dans gross assets/NAV et exclues du cash disponible |
| M03 autorité unique, aucun ledger parallèle | `SUPPORTED_AND_VERIFIED` | adapter + counts avant/après |
| Cash natif/réservé/disponible | `SUPPORTED_AND_VERIFIED` | scénario réservation |
| Cash multi-devise avec FX direct/inverse | `SUPPORTED_AND_VERIFIED` | USD/EUR et GBP/EUR synthétiques |
| Actions/ETF avec prix close/last/mid/reference | `SUPPORTED_AND_VERIFIED` | sélection versionnée |
| Unité GBX/GBP explicite | `SUPPORTED_AND_VERIFIED` | test `QuoteUnit.minor_unit` |
| Crypto fractionnelle | `SUPPORTED_AND_VERIFIED` | quantité `0.125`, précision Decimal |
| Prix/FX stale, futur, missing, disponibilité inconnue | `SUPPORTED_AND_VERIFIED` | tests quality et AS_KNOWN |
| NAV partielle avec `null`, jamais zéro implicite | `SUPPORTED_AND_VERIFIED` | missing-data et fixture contrat |
| Réalisé/non réalisé/simple return | `SUPPORTED_WITH_LIMITATIONS` | résultats synthétiques ; flux externes complexes hors M05 |
| Allocations descriptives | `SUPPORTED_WITH_LIMITATIONS` | instrument/listing/cash ; pas de look-through ETF |
| Exposition préparatoire | `SUPPORTED_WITH_LIMITATIONS` | classe connue/UNKNOWN ; pas de moteur risque |
| Historique as-known et snapshot immutable | `SUPPORTED_AND_VERIFIED` | timestamps, migration 0004, insert-only |
| Preuves minimales prix/FX persistées | `SUPPORTED_AND_VERIFIED` | `valuation_evidence`, test fermeture/réouverture |
| Réconciliation NAV/comptabilité | `SUPPORTED_WITH_LIMITATIONS` | M03 replay/reconcile ; pas d'analytics de performance complète |
| Liquidation hypothétique | `SUPPORTED_WITH_LIMITATIONS` | slippage/commission/FX synthétiques ; aucun impôt réel |
| CLI synthétique et JSON | `SUPPORTED_AND_VERIFIED` | `capital valuation demo`, scénarios isolés |
| EUR | `SUPPORTED_AND_VERIFIED` | devise de référence du contexte M03 |
| FX cross-rate | `DEFERRED` | seuls chemins direct/inverse sont admissibles |
| Coût de revient | `SUPPORTED_WITH_LIMITATIONS` | lu depuis M03, jamais recalculé ; coût absent qualifié |
| Commissions déjà comptabilisées | `SUPPORTED_AND_VERIFIED` | non déduites une seconde fois |
| Ordres/exécutions M04 | `SUPPORTED_WITH_LIMITATIONS` | état lu indirectement via M03 ; aucune valeur pending ajoutée |
| Corporate actions M07.1 synthétiques/offline | `SUPPORTED_WITH_LIMITATIONS` | révisions, droits, income, split/CIL et revue; aucun provider officiel |
| Corporate actions comptabilisées par M06 | `DEFERRED` | M06 reste détection/qualification seulement; M07.1 porte la comptabilisation |
| Calendrier réel / providers live | `DEFERRED` | données synthétiques seulement |
| Fiscalité after-tax | `DEFERRED` | aucun taux ni NAV fiscale inventé |
| Moteur de risque complet | `DEFERRED` | hors périmètre |
| FastAPI, React, MCP, Hermes/Strata | `NOT_IMPLEMENTED` | interdits par le périmètre |

## M06 — données de marché

| Capacité | Statut | Preuve / limite |
|---|---|---|
| Modèle canonique immutable observation/quote/trade/barre/FX | `SUPPORTED_AND_VERIFIED` | `domain/market_data`, tests offline et contrats JSON |
| Decimal, timestamps UTC et provenance event/available/received/ingested/system_available/provider_published | `SUPPORTED_AND_VERIFIED` | invariants de domaine, schéma et tests temporels; publication provider reste `null` si non démontrée |
| Identité instrument/listing distincte du ticker | `SUPPORTED_AND_VERIFIED` | `InstrumentIdentity`, `InstrumentListingIdentity`, mapping versionné |
| Mappings providers avec états ambiguous/conflicted/expired | `SUPPORTED_WITH_LIMITATIONS` | modèle et persistance versionnée; résolution humaine complète différée |
| Provider Protocol interchangeable | `SUPPORTED_AND_VERIFIED` | `MarketDataProviderProtocol`, registry et provider synthétique |
| Actions/ETF adaptateur public | `SUPPORTED_WITH_LIMITATIONS` | Yahoo Chart HTTPS, parsing OHLCV, identité/devise/unité et fixtures; live/termes non vérifiés |
| Crypto adaptateur public | `SUPPORTED_WITH_LIMITATIONS` | Kraken OHLC/Spread/Trades HTTPS; erreur métier HTTP 200 et barre courante non engagée rejetées; live non vérifié |
| FX référence public | `SUPPORTED_WITH_LIMITATIONS` | BCE SDMX CSV et Frankfurter v2 JSON, paires directes; publication/licence/live non vérifiées |
| Provider synthétique déterministe offline | `SUPPORTED_AND_VERIFIED` | fixtures, `capital market demo`, tests |
| Live provider vérifié | `NOT_VERIFIED` | transport/parser offline vérifiés; réseau verrouillé par défaut, aucune sonde adaptateur Hermes comptée comme preuve |
| Base `market.sqlite3` indépendante | `SUPPORTED_AND_VERIFIED` | `market_0001_initial`, WAL, foreign keys, integrity ok |
| Révisions/idempotence/corrections insert-only | `SUPPORTED_AND_VERIFIED` | repository, test revision 2 et idempotence |
| Cache local hashé et fallback | `SUPPORTED_AND_VERIFIED` | `MarketCache` branché à l'acquisition; replay `CACHE_ONLY`, hash, TTL et issues `NETWORK_DISABLED`/`STALE_RESPONSE` |
| Normalisation et issues structurées | `SUPPORTED_AND_VERIFIED` | validation future, adjustment, calendrier, provider errors |
| Missing/future/stale/ambiguous/incompatible | `SUPPORTED_AND_VERIFIED` | tests M06 et sélection refusée/qualifiée |
| `AS_KNOWN` et `ECONOMIC_RECONSTRUCTION` | `SUPPORTED_AND_VERIFIED` | cutoff/knowledge mode dans request/selection |
| Qualité display/research/valuation/execution séparée | `SUPPORTED_AND_VERIFIED` | quatre flags et qualification M04 |
| Calendrier séances/fraîcheur | `SUPPORTED_WITH_LIMITATIONS` | `exchange_calendars` 4.13.4 pour venues supportées, fallback local/synthétique qualifié; suspension officielle non prouvée et broker interdit |
| Transport HTTPS contrôlé et résilience | `SUPPORTED_AND_VERIFIED` | allowlist HTTPS, bornes, retries/backoff/jitter, `Retry-After`, rate limiter, déduplication, circuit breaker; tests sans socket |
| Santé provider et vérification live | `SUPPORTED_WITH_LIMITATIONS` | health expose disabled/not-verified/error; aucune condition live ou licence déduite |
| Refresh/reprise offline déterministe | `SUPPORTED_WITH_LIMITATIONS` | `plan_refresh`, `refresh --dry-run`, cache; aucun scheduler |
| Adaptateur M06→M05 sans réseau | `SUPPORTED_AND_VERIFIED` | `M05MarketDataAdapter`, demo NAV `10505 EUR` |
| Qualification M06→M04 sans réécriture broker | `SUPPORTED_AND_VERIFIED` | `qualify_for_m04`, aucun posting |
| Performance synthétique 10/50/100/500 | `SUPPORTED_AND_VERIFIED` | test exécuté; mesures consignées dans M06 report |
| Corporate actions comptabilisées | `DEFERRED` | M06 détecte/qualifie seulement |
| Trading réel, credentials, services permanents | `NOT_IMPLEMENTED` | interdits par le périmètre |
| M07.1 | `SUPPORTED_WITH_LIMITATIONS` | `0005_corporate_actions`, M03 atomicité, fixtures/tests/CLI; synthetic/offline only |

## Revue Ruff

Le nombre `171 files already formatted` du rapport M04 correspond à une commande scoped historique sur `backend/src backend/tests backend/migrations`. Une commande historique M03 annonçait `224`, mais son périmètre exact et sa version ne sont pas conservés dans le workspace; il est donc incorrect d'en déduire une cause précise. La vérification reproductible M05 a observé `194` sur le périmètre `backend/src backend/tests backend/migrations` et `285` avec `ruff format --check .`, qui inclut le périmètre projet plus large reconnu par Ruff et les nouveaux fichiers M05. Ces nombres sont des compteurs de fichiers visités, pas des indicateurs de qualité distincts.

## Précision et portabilité

Les calculs utilisent `Decimal` et les helpers M02; SQLite stocke les nombres comptables en texte. Les résultats affichés sont séparés de la précision interne. Le code reste platform-independent; seule la validation Linux/WSL est observée et Windows natif reste différé.
