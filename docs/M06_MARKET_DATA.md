# M06 — Pipeline de données de marché

M06 ajoute une autorité limitée aux observations externes et à leur provenance. Elle ne devient pas une autorité comptable. `capital.sqlite3` conserve M03–M05; `market.sqlite3` conserve uniquement le catalogue marché, les mappings, les observations, les révisions, les issues, les sessions, les acquisitions et le cache local.

## Usage offline

```text
capital market db upgrade
capital market status --json
capital market providers --json
capital market health --json
capital market quote --listing-id LISTING-1 --acquire --json
capital market history --listing-id LISTING-1 --json
capital market fx --base EUR --quote USD --json
capital market calendar --venue XPAR --json
capital market refresh --listing-id LISTING-1 --dry-run --json
capital market reconcile --json
capital market demo --scenario reference --json
capital market demo --scenario stale-data --json
capital market demo --scenario provider-correction --json
capital market demo --scenario broker-integration --json
capital market probe --provider kraken.public --symbol XBT/USD --json
```

La commande `quote` n'acquiert rien sans `--acquire`. Le provider synthétique est le seul provider normal de démonstration; il ne représente pas un marché réel. Les tests utilisent des chemins temporaires.

## Réseau

`HC_ENABLE_NETWORK_PROVIDERS=false` reste le verrou global. Les adaptateurs Yahoo Finance, Kraken Public, BCE et Frankfurter construisent désormais une requête HTTPS allowlistée, bornée et injectable, puis rejettent les erreurs métier même sous HTTP 200. Aucun appel n'est effectué sans le verrou global et sans une commande `market probe --confirm-network` dédiée.

La chaîne opérationnelle est : réponse brute → parsing fournisseur → normalisation `Decimal`/identité/devise/unité → temporalité → qualité/session → observation canonique → révision append-only → sélection. La réponse brute est hashée; le cache conserve la réponse et son `received_at`, jamais un prix ou un timestamp économique inventé.

Résilience : timeout connect/read, taille maximale, redirections HTTPS allowlistées, retries bornés, backoff exponentiel avec jitter, respect de `Retry-After`, rate limiter monotone, déduplication courte et circuit breaker. Une réponse cache-only est explicitement `CACHE_ONLY` avec issue `NETWORK_DISABLED` et, si nécessaire, `STALE_RESPONSE`.

Les quatre adaptateurs sont `IMPLEMENTED_OFFLINE_VERIFIED` pour leur transport/parser via fixtures injectées, mais restent `LIVE_NOT_VERIFIED` et `TERMS_UNVERIFIED` tant qu'une sonde publique séparée n'a pas produit une preuve. La commande `market probe` est one-shot, publique, sans credential et limitée à une requête; elle n'est pas exécutée dans `health`.


## Admissibilité temporelle

La représentation distingue explicitement :

- `market_event_at` : instant économique fourni par le provider;
- `provider_published_at` : publication provider seulement lorsqu'elle est démontrée, sinon `null`;
- `available_at` : borne de disponibilité utilisée par la sélection historique;
- `received_at` : réception de la réponse brute;
- `ingested_at` : écriture/normalisation dans M06;
- `system_available_at` : réponse devenue disponible pour le système, distincte dans le contrat même lorsqu'elle coïncide avec `received_at`;
- `knowledge_cutoff` : borne portée par la requête, jamais inventée dans l'observation.

`AS_KNOWN` refuse une donnée dont la disponibilité n'est pas démontrée à la cutoff. `ECONOMIC_RECONSTRUCTION` permet d'étudier une reconstruction ultérieure, mais ne la transforme pas en connaissance historique. Les observations futures, stale, ambiguës ou incompatibles sont refusées ou qualifiées. Une correction est une nouvelle révision append-only; l'ancienne observation reste consultable.


## Qualité et sessions

Les états de validation, fraîcheur et session sont séparés. Les scopes display/research/valuation/execution sont quatre décisions indépendantes. `calendar --source auto` utilise `exchange_calendars` pour XPAR/XAMS/XETR/XLON/XNYS/XNAS/XTKS quand la bibliothèque est installée; son statut est `LIBRARY_REPRODUCIBLE_NOT_OFFICIAL_EXCHANGE_ATTESTATION`. `--source local` utilise le fallback déterministe, qualifié `LOCAL_WEEKDAY_APPROXIMATION_NOT_BROKER_AUTHORIZATION`; la crypto UTC est `SYNTHETIC_CONTINUOUS_APPROXIMATION`. Aucun de ces calendriers n'autorise à lui seul le broker.


## Intégrations

`M05MarketDataAdapter` convertit uniquement une sélection M06 déjà admissible en `Price`/`FxObservation` M05. Le moteur M05 n'effectue aucun appel réseau. `qualify_for_m04` renvoie une qualification contrôlée et ne soumet aucun ordre. M03 reste l'unique autorité comptable et M04 l'autorité PAPER d'exécution.

Le scénario `capital market demo` persiste deux prix dans une base temporaire M06, les sélectionne puis les convertit vers M05. Il conserve NAV `10505 EUR`, résultat économique `505 EUR`, rendement `0.0505`; aucun capital.sqlite3 n'est créé ou muté.

## Contrats JSON

Les contrats détaillés sont dans `docs/contracts/M06_JSON_CONTRACTS.md`. Les schémas machine-readable associés sont `docs/contracts/m06_market_observation.schema.json`, `m06_selection.schema.json`, `m06_provider.schema.json` et `m06_reconciliation.schema.json`.
