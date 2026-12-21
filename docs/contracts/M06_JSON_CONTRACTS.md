# Contrats JSON M06

Les contrats M06 sont des preuves d'observations, jamais des ordres ni des soldes. Les montants, prix, volumes et taux sont des chaînes décimales. Les instants sont UTC avec suffixe `Z`; une information inconnue est `null`, jamais `0` ou une parité implicite.

## Observation

```json
{
  "schema": "m06.market_observation.v1",
  "kind": "PriceObservation",
  "observation_id": "synthetic.m06:observation-1",
  "instrument_id": "INSTRUMENT-EQUITY-1",
  "listing_id": "LISTING-XPAR-1",
  "provider_id": "synthetic.m06",
  "observation_type": "CLOSE",
  "market_event_at": "2026-01-02T16:00:00Z",
  "available_at": "2026-01-02T16:00:00Z",
  "system_available_at": "2026-01-02T16:00:01Z",
  "received_at": "2026-01-02T16:00:01Z",
  "ingested_at": "2026-01-02T16:00:02Z",
  "value": "550.00",
  "currency": "EUR",
  "quote_unit": "STANDARD",
  "adjustment": "RAW_UNADJUSTED",
  "knowledge_mode": "AS_KNOWN",
  "revision": 1,
  "provenance": {
    "provider_id": "synthetic.m06",
    "source": "synthetic.m06",
    "source_reference": "fixture:m06-equity",
    "observed_at": "2026-01-02T16:00:00Z",
    "available_at": "2026-01-02T16:00:00Z",
    "received_at": "2026-01-02T16:00:01Z",
    "ingested_at": "2026-01-02T16:00:02Z",
    "raw_payload_hash": null,
    "provider_revision": null,
    "provider_published_at": null,
    "system_available_at": "2026-01-02T16:00:01Z"
  },
  "quality": {
    "validation": "VALID",
    "freshness": "FRESH",
    "display_eligible": true,
    "research_eligible": true,
    "valuation_eligible": true,
    "execution_eligible": false,
    "session_state": "CLOSED",
    "quality_score": null,
    "issues": []
  }
}
```

## Quote et barre

Une quote porte `bid`, `ask` et refuse `bid > ask`. Une barre porte `open`, `high`, `low`, `close`, `volume`, `granularity` et `is_complete`; une barre non terminée n'est pas éligible à la valorisation. Le type `BID_ASK` n'est pas interchangeable avec `CLOSE`.

## FX

```json
{
  "schema": "m06.fx_observation.v1",
  "kind": "FXRateObservation",
  "base_currency": "EUR",
  "quote_currency": "USD",
  "rate": "1.10",
  "observation_type": "FX_REFERENCE",
  "knowledge_mode": "AS_KNOWN"
}
```

Ce taux signifie `1 EUR = 1.10 USD`. Il permet `1100 USD = 1000 EUR` par conversion inverse explicite. Aucun stablecoin n'est déclaré égal à USD sans observation.

## Sélection

Une sélection contient `status` (`SELECTED`, `MISSING`, `REJECTED`, `STALE`, `AMBIGUOUS`), l'observation éventuelle, les issues, la requête, l'instant de sélection et le mode `AS_KNOWN` ou `ECONOMIC_RECONSTRUCTION`. Les sélections refusées restent exportables pour audit.

## Provider et santé

Les capacités déclarent les actifs, granularités, historique, quotes, FX, credentials, endpoint et `capability_status`. `implementation_status` sépare l'implémentation offline vérifiée de `live_status`; ainsi Yahoo Finance, Kraken public, BCE et Frankfurter peuvent être `IMPLEMENTED_OFFLINE_VERIFIED` tout en restant `LIVE_NOT_VERIFIED` et `terms_verified=false`. Une sonde séparée et bornée ne change pas rétroactivement les preuves offline.

## Erreurs et qualité

Codes principaux: `NETWORK_DISABLED`, `INVALID_RESPONSE`, `UNKNOWN_SYMBOL`, `EMPTY_RESPONSE`, `FUTURE_TIMESTAMP`, `STALE_RESPONSE`, `NOT_AVAILABLE_AT_CUTOFF`, `OBSERVATION_AMBIGUOUS`, `CALENDAR_UNKNOWN`, `CORPORATE_ACTION_UNRESOLVED`. La qualité d'affichage, de recherche, de valorisation et d'exécution est séparée dans quatre booléens. Une donnée acceptable pour l'affichage peut rester interdite à M05 ou M04.
