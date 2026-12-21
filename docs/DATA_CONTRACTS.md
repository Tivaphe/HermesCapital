# Contrats de données financiers

## Statut

Ces contrats sont préparatoires. Ils décrivent les échanges futurs entre domaine, services, API, dashboard et MCP sans implémenter de serveur.

## Règles communes

- Decimal financier : chaîne JSON ;
- UUID et identifiants métier : chaîne ;
- enum : valeur stable en majuscules ;
- timestamp : ISO 8601 UTC avec `Z` ;
- `null` pour une information inconnue ou non applicable, jamais zéro par défaut ;
- provenance explicite lorsqu'une donnée vient d'une source ;
- aucune information privée d'observateur dans les objets exposés au gestionnaire.

## Contrats d'exemple

Les exemples synthétiques sont dans `fixtures/contracts/` :

- `money.json` ;
- `exchange_rate.json` ;
- `financial_instrument.json` ;
- `instrument_listing.json` ;
- `position_snapshot.json` ;
- `fund.json` ;
- `investment_mandate.json` ;
- `m04_order_submission.json` ;
- `m04_market_observation.json` ;
- `m04_execution_event.json`.

## Money

```json
{"amount": "10000.00", "currency": "EUR"}
```

## Quantity

```json
{"value": "0.00000001"}
```

## ExchangeRate

```json
{
  "base_currency": "EUR",
  "quote_currency": "USD",
  "rate": "1.100000",
  "market_event_at": "2026-01-02T16:00:00Z",
  "market_data_available_at": "2026-01-02T16:00:00Z"
}
```

## Instrument et listing

L'InstrumentId est commun aux listings, tandis que ListingId et VenueId sont différents. Un symbole n'est jamais suffisant pour une jointure métier.

## Contrats M04

Les schémas JSON offline sont dans `docs/contracts/` : soumission d'ordre, observation de marché et événement d'exécution. Le mode est obligatoirement `PAPER`, le settlement V1 est `EUR`, les nombres financiers restent des chaînes et un fill référence une transaction M03. Les sessions, disponibilités et provenances rendent l'absence de look-ahead vérifiable.

## Versionnement

Les contrats ne sont pas une API réseau publique. Toute modification incompatible doit ajouter une version, un test de round-trip et un rapport de compatibilité ; elle ne réécrit pas `v1`.
