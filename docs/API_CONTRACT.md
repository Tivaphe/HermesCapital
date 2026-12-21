# Contrat API local

## Statut

L'API n'est pas implémentée au jalon M00. Les conventions ci-dessous servent de contrat préparatoire pour M08.

## Principes

- API locale uniquement par défaut ;
- endpoints versionnés (`/api/v1`) ;
- validation côté serveur ;
- aucune écriture directe depuis le navigateur dans SQLite ;
- erreurs structurées et non silencieuses ;
- données et capacités filtrées par rôle ;
- idempotency key obligatoire pour les commandes mutantes.

## Ressources prévues

```text
GET  /api/v1/health
GET  /api/v1/funds/{fund_id}
GET  /api/v1/funds/{fund_id}/portfolio
GET  /api/v1/funds/{fund_id}/transactions
GET  /api/v1/funds/{fund_id}/valuation
POST /api/v1/funds/{fund_id}/orders
GET  /api/v1/funds/{fund_id}/decisions
GET  /api/v1/market/instruments/{instrument_id}
```

Ces routes sont indicatives et ne doivent pas être considérées comme disponibles tant qu'elles ne sont pas testées et documentées par M08.

## Erreur type future

```json
{
  "error": {
    "code": "INSUFFICIENT_CASH",
    "message": "Liquidités insuffisantes",
    "retryable": false,
    "request_id": "..."
  }
}
```

Un message destiné à l'utilisateur peut être en français ; les codes techniques restent stables et en anglais.

## Sécurité

Un body JSON, un prompt ou un prix fourni par l'agent ne contourne pas les règles du serveur. Les mutations sont refusées en cas de mode non-paper, de donnée de marché inadmissible, de mandat absent, d'idempotence déjà consommée ou de limite dépassée.
