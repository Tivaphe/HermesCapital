# Backend

Le backend Python est le monolithe modulaire du domaine financier, des services applicatifs, de l'API et du serveur local. Les autorités financières M03–M07.1 restent dans leurs services existants ; M08 ajoute seulement une frontière HTTP/CLI contrôlée.

## API M08

- factory FastAPI dans `src/hermes_capital/api/application.py` ;
- serveur foreground `uv run capital-core` sur `127.0.0.1:8766` ;
- routes versionnées `/api/v1`, bearer opaque, principals, permissions et scopes ;
- migration administrative `migrations/versions/0006_api_security.py` ;
- contrat `../docs/contracts/openapi/v1.json` ;
- demo HTTP isolée `uv run capital api demo --json` ;
- tests HTTP dans `tests/integration/api` et contrat OpenAPI dans `tests/contracts/api`.

Le serveur ne migre pas, ne provisionne pas de token, ne crée pas de fonds et ne démarre aucune mutation financière au lancement. Les opérations exposées restent les lectures M03–M07.1 et les mutations `PAPER` M04 effectivement autorisées ; le trading réel, les dépôts, retraits, resets, SQL générique et accès arbitraire sont absents.

```text
uv run capital api status --json
uv run capital api routes
uv run capital api openapi --output docs/contracts/openapi/v1.json
uv run capital api demo --json
uv run pytest -q tests/integration/api tests/contracts/api
```
