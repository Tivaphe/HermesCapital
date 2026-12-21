# Roadmap

Les jalons restent séquentiels et nécessitent une décision explicite. M00, M01 et M02 sont conservés. M03, M04, M05, M06 et M06.1 sont terminés avec réserves. M07.1 est clôturé avec réserves après l'acceptance financière finale de Phase I, limitée aux corporate actions synthétiques/offline. M08 est explicitement autorisé et limité à l'API HTTP locale, authentifiée, versionnée, offline/PAPER et documentée. M09 a depuis reçu une autorisation propriétaire explicite et a commencé, strictement limité au tableau de bord initial en lecture seule ; les jalons suivants restent interdits.

| Jalon | Objet | État / critère de sortie |
|---|---|---|
| M00 | Initialisation | terminé |
| M01 | Socle technique | terminé |
| M02 | Domaine financier | `M02_COMPLETE_WITH_RESERVATIONS` |
| M02.5 | Continuité et portabilité | checkpoint; Windows/export externe non prouvés |
| M03 | Comptabilité | `M03_COMPLETE_WITH_RESERVATIONS` |
| M04 | Broker fictif PAPER | `M04_COMPLETE_WITH_RESERVATIONS` |
| M05 | Valorisation et NAV | `M05_COMPLETE_WITH_RESERVATIONS` |
| M06 | Market Data Providers and Financial Data Pipeline | `M06_COMPLETE_WITH_RESERVATIONS` |
| M06.1 | Operational readiness, provider verification and financial integration | `COMPLETE_WITH_RESERVATIONS` — live non vérifié |
| M07.1 | Corporate actions and investment income | `COMPLETE_WITH_RESERVATIONS` — acceptance Phase I PASS, migration 0005, M03 atomicité, fixtures, contrats, tests offline et CLI; réserves synthétiques/offline documentées |
| M08 | API HTTP locale | `M08 AUTHORIZED: YES` — implémentée avec réserves ; migration 0006 explicite, bearer local, scopes, OpenAPI, CLI, demo offline et tests HTTP |
| M09 | Frontend initial | `AUTHORIZED / IN_PROGRESS` — dashboard local, synthétique/PAPER, lecture seule ; voir `docs/milestones/M09-frontend-initial.md` |
| M10 | Performance complète | interdit |
| M11 | Fiscalité | interdit |
| M12+ | Risque, benchmarks, MCP, Hermes, mémoire, apprentissage, etc. | interdit |

## M05 autorisé après M04

M05 reçoit une autorisation propriétaire explicite. Il doit rester synthétique, offline, platform-independent et strictement read-only vis-à-vis du ledger M03, des réservations, positions, coûts, ordres et exécutions M04. Le domaine utilise `Decimal`, des timestamps UTC injectés, des politiques de prix/FX versionnées, une révision M03 cohérente et des inconnues explicites.

Le périmètre livré couvre le snapshot, le cash, les positions ouvertes/fermées, GBX/GBP, crypto fractionnelle, FX direct/inverse, qualité/fraîcheur, NAV partielle, résultats, rendement simple, allocations, exposition préparatoire, historique as-known, preuves minimales, réconciliation, liquidation hypothétique, CLI et contrats JSON. La migration `0004_valuation` suit `0003_broker` sans réécriture historique.

## M06 livré et M06.1 clôturé

M06 ajoute le pipeline offline-first décrit dans [`docs/milestones/M06-market-data.md`](docs/milestones/M06-market-data.md) et [`docs/M06_MARKET_DATA.md`](docs/M06_MARKET_DATA.md). M06.1 complète le transport HTTPS contrôlé, les parseurs publics, le cache/fallback, la résilience, les calendriers qualifiés, les contrats et les scénarios CLI dans [`docs/milestones/M06.1-operational-readiness.md`](docs/milestones/M06.1-operational-readiness.md). La frontière s'arrête aux observations, mappings, provenance, qualité et sélection; M03 reste l'autorité comptable, M04 l'autorité PAPER d'exécution et M05 l'autorité de valorisation.

La clôture M06.1 ne valait pas autorisation générale pour le trading réel ou une expérience officielle. M07.1 reste limité au traitement synthétique/offline décrit dans [`docs/architecture/m07_corporate_actions.md`](docs/architecture/m07_corporate_actions.md); `OFFICIAL EXPERIMENT: NOT STARTED`, `REAL TRADING: DISABLED`, aucun compte réel, dépôt distant, push, commit automatique ou licence ne doit être créé.
