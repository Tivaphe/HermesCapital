# Contrat OpenAPI M08

Le fichier [`v1.json`](v1.json) est exporté par la factory FastAPI sans démarrer de serveur et sans ouvrir de credential :

```text
uv run capital api openapi --output docs/contracts/openapi/v1.json
```

La sortie doit rester reproductible pour un même arbre de code. Les valeurs financières ne contiennent pas de nombre flottant métier et aucun token n'est présent dans le document. La documentation interactive est désactivée ; le document HTTP `/api/v1/system/openapi.json` nécessite `system.read`.

Le contrat décrit une API locale de simulation/PAPER. Il ne constitue pas une autorisation de trading réel, de provider live, de dépôt, de reset comptable ou d'expérience officielle.
