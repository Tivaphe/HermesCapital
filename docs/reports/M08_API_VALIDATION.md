# Rapport de validation M08 — API HTTP locale

**Date de validation : 20 décembre 2026**  
**Cible : `0.8.0-dev` / `0.8.0.dev0`**  
**Périmètre : FastAPI local, bearer opaque, HTTP versionné, lecture M03–M07.1 et mutations PAPER M04**

## Résultat

M08 est implémenté avec réserves explicites. Les preuves exécutées ne déclarent pas de capacité live, de trading réel, d'expérience officielle ou de calcul NAV complet sans données et adaptateur de confiance.

| Contrôle | Résultat observé |
|---|---|
| `uv lock` après bump de version | PASS ; lockfile régénéré par `uv` |
| Ruff sur les fichiers M08 | PASS |
| Ruff format | PASS |
| mypy sur API, CLI et façade financière | PASS |
| suite complète | PASS — `252 passed` |
| tests HTTP M08 | PASS — `8 passed` (+ contrat OpenAPI `1 passed`) |
| `uv run capital version --json` | `0.8.0.dev0` / `0.8.0-dev` |
| `uv run capital api demo --json` | PASS ; réseau `false`, trading réel `false` |
| serveur `uv run capital-core` | PASS sur `127.0.0.1:8766`, un worker, reload désactivé |
| `GET /health/live` réel | `200` |
| `GET /health/ready` réel sans bearer | `401`, readiness protégée ; aucune migration implicite |
| `GET /docs` réel | `404 application/problem+json`, documentation interactive désactivée |
| OpenAPI exporté | PASS ; 46 chemins, bearer `bearerAuth`, aucun token |

## Parcours HTTP traversé

Le test et la demo utilisent une base SQLite temporaire migrée explicitement vers `0006_api_security`, un fonds synthétique M03 et un listing/session M04 enregistrés dans l'application de test. Le parcours traverse réellement la pile FastAPI/ASGI :

1. liveness anonyme ;
2. refus `401` sans bearer ;
3. lecture de version et de fonds sous permission server-side ;
4. sortie des montants en chaînes décimales ;
5. refus d'un rôle `OBSERVER` sur preview d'ordre ;
6. refus d'un autre fonds par isolation de scope ;
7. preview PAPER non mutante ;
8. soumission PAPER `201` avec clé d'idempotence ;
9. replay identique renvoyant le même ordre ;
10. payload différent avec la même clé refusé en `409` ;
11. annulation PAPER explicite ;
12. redémarrage de l'application et ré-authentification par hash persisté ;
13. événements d'audit structurés pour succès et refus ;
14. OpenAPI protégé et sans credential.

La demo CLI restitue uniquement des statuts, un identifiant d'ordre synthétique et des indicateurs de sécurité ; elle ne restitue jamais le bearer token.

## Contrôles de frontière

- **Loopback :** les hôtes autres que `127.0.0.1`, `localhost` et `::1` sont refusés ; l'API ne remplace pas ce contrôle par CORS.
- **Ports :** le défaut est `127.0.0.1:8766`; `8765`, `8767` et `8080` restent hors de l'écoute M08.
- **Base :** le démarrage ouvre seulement les fichiers existants ; il n'applique ni migration ni création financière.
- **Sécurité :** le token est hashé SHA-256, les permissions sont reconstituées depuis le rôle stocké, et le scope fonds/compte est vérifié avant la façade financière.
- **Ledger :** la façade appelle M03, sans second ledger ni SQL écrit dans les routes.
- **Broker :** les seules mutations exposées sont preview, soumission et annulation `PAPER`; l'exécution dépend des règles M04 existantes.
- **Valorisation :** le résumé lit les snapshots M05 ; sans snapshot, il renvoie `UNAVAILABLE`. Le calcul exige un adaptateur de sélection injecté et trusted.
- **Marché :** les routes sont offline-first et ne déclenchent aucun refresh provider implicite.
- **Corporate actions :** les routes sont read-only et réutilisent le service M07.1 ; les actions inconnues ne sont pas traitées comme des listes vides.
- **Idempotence :** les enregistrements sont persistants et uniques par principal/fonds/opération/clé ; les écritures financières restent dans les transactions des autorités M03/M04/M07.1.

## État runtime non muté

La vérification `capital api status --json` a été faite sans migration ni provisionnement dans le runtime de développement. Elle signale la base capital au revision `0005_corporate_actions`, le head `0006_api_security` et `security_schema_ready: false`. Le serveur démarre alors pour répondre à liveness, mais refuse proprement readiness et authentification métier.

Cette situation est intentionnelle : l'étape suivante, si le propriétaire la décide, est une migration administrative explicite puis un provisionnement local ponctuel par scope connu. Aucun token, fonds, capital, ordre, provider ou credential réel n'a été créé dans l'environnement de l'utilisateur.

## Fichiers de preuve

- `backend/src/hermes_capital/api/application.py` — factory, lifespan, loopback, headers et handlers ;
- `backend/src/hermes_capital/api/security/` — principals, hash, permissions, idempotence et audit ;
- `backend/src/hermes_capital/services/application/financial.py` — façade M03–M07.1 ;
- `backend/tests/integration/api/test_http_api.py` — contrat HTTP traversant ;
- `backend/src/hermes_capital/api/demo.py` — parcours offline isolé ;
- `docs/contracts/openapi/v1.json` — contrat OpenAPI exporté ;
- `backend/migrations/versions/0006_api_security.py` — migration explicite non implicite.

## Décision

`M08 AUTHORIZED: YES` et `M08 STARTED: YES`. M08 est livrable pour son périmètre local, authentifié, versionné et offline, avec les limites ci-dessus. Ne pas commencer M09 ni aucune fonctionnalité frontend, MCP, Hermes Agent, Strata, worker permanent, compte réel, expérience officielle ou trading réel.
