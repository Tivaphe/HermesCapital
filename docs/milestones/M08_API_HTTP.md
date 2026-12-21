# M08 — API HTTP locale Hermes Capital

## Décision de périmètre

M08 ajoute la première façade HTTP locale de Hermes Capital, en version `0.8.0-dev` / `0.8.0.dev0`. Elle ne reconstruit aucun service financier :

- M03 reste l'autorité du ledger et des soldes ;
- M04 reste l'autorité des ordres, réservations et exécutions `PAPER` ;
- M05 reste l'autorité des snapshots de valorisation ;
- M06 reste l'autorité des observations et de leur provenance ;
- M07.1 reste l'autorité des corporate actions et revenus d'investissement.

La couche HTTP est une frontière d'accès, d'autorisation, de sérialisation, d'idempotence et d'audit. Les routes n'écrivent pas de SQL métier et ne calculent pas de NAV parallèle.

## Démarrage sûr

Le serveur par défaut est volontairement local et au premier plan :

```text
uv run capital-core
```

Configuration par défaut : `127.0.0.1:8766`. Le port `8765` de l'observer, `8767` et `8080` ne sont pas utilisés par M08. Le serveur accepte uniquement les hôtes loopback explicitement autorisés, utilise un seul worker, et désactive `reload`.

Le démarrage :

- ne lance aucune migration ;
- ne crée ni fonds, ni capital, ni compte, ni token, ni ordre ;
- ne rafraîchit aucun provider ;
- ne poste aucune écriture financière ;
- ne démarre aucun worker permanent.

`GET /health/live` ne nécessite aucune base. `GET /health/ready` exige le bearer d'un principal doté de `system.read`, reste volontairement peu bavard et renvoie `503` tant que la base capital n'est pas au head de migration. Sans authentification, il renvoie `401`. La readiness ne déclenche aucune réparation.

## Migration et tokens

La migration M08 est `0006_api_security`, dérivée de `0005_corporate_actions`. Elle crée seulement les tables techniques de principals, credentials hashés, idempotence et audit. Son application est une action administrative explicite :

```text
uv run capital db upgrade --environment development
```

Le provisionnement est séparé du démarrage :

```text
uv run capital api principal create \
  --name "Propriétaire local" \
  --role OWNER \
  --fund-id <fund-id> \
  --account-id <account-id>
```

La commande affiche le token une seule fois. Le token complet n'est pas stocké : seule son empreinte SHA-256 et un court préfixe d'identification sont conservés. Aucun token n'est placé dans une URL, dans l'OpenAPI, dans les journaux d'audit ou dans une réponse d'API métier. La révocation et la rotation sont explicites :

```text
uv run capital api principal list
uv run capital api principal rotate --principal-id <principal-id>
uv run capital api principal revoke --principal-id <principal-id>
```

Les permissions sont calculées côté serveur à partir du rôle. Un client ne peut pas s'attribuer une permission et une absence de scope fonds ou compte est traitée comme une ressource non disponible.

## Contrat HTTP

Les réponses normales utilisent une enveloppe stable : `data`, `meta`, `issues`, et éventuellement `page`. Les montants `Decimal`, quantités et taux financiers sortent en chaînes décimales ; aucun flottant financier n'est introduit par la sérialisation. Chaque réponse porte un `X-Request-ID` et des métadonnées d'environnement et de simulation.

Les erreurs attendues sont compatibles RFC 9457 (`application/problem+json`) et comprennent `type`, `title`, `status`, `code`, `request_id` et `detail`. Les messages n'exposent ni SQL, ni chemin secret, ni token.

Les lectures paginées ont une borne serveur maximale de 200 éléments. Les mutations exigent un `Idempotency-Key` ASCII borné. La clé est liée au principal, au fonds, à l'opération et au hash de payload ; un replay identique réutilise la réponse persistée et un payload différent renvoie `409 IDEMPOTENCY_CONFLICT`.

L'OpenAPI est reproductible et exportable sans démarrer le serveur :

```text
uv run capital api openapi --output docs/contracts/openapi/v1.json
```

La documentation interactive `/docs` et `/redoc` est désactivée. Le document HTTP d'OpenAPI est lui-même protégé par `system.read` à `/api/v1/system/openapi.json`.

## Routes exposées

- `/health/live`, `/health/ready` : liveness et readiness minimale ;
- `/api/v1/system/version`, `status`, `me`, `capabilities` : état non financier contrôlé, identité et matrice de capacités ;
- `/api/v1/funds` : fonds et comptes autorisés ;
- `/api/v1/funds/{fund_id}/portfolio/*` : positions, cash, créances, allocations et résumé ;
- `/api/v1/funds/{fund_id}/transactions` et `/ledger/*` : lectures comptables M03 ;
- `/api/v1/funds/{fund_id}/valuations/*` : snapshots M05, preuves et calcul explicitement injecté ;
- `/api/v1/funds/{fund_id}/orders/*` et `/executions` : lecture, preview, soumission et annulation PAPER M04 ;
- `/api/v1/market/*` : providers, qualité, issues, quote et historique M06 ;
- `/api/v1/funds/{fund_id}/corporate-actions/*` : actions, revue, droits, paiements et réconciliation M07.1.

Aucun endpoint de dépôt, retrait, reset, réécriture du ledger, injection de prix ou FX, override d'exécution, SQL générique, accès fichier, Python arbitraire ou trading réel n'est publié.

## Capacités honnêtes

`GET /api/v1/system/capabilities` sépare le support de code, l'activation runtime, l'autorisation du principal et les limitations. En particulier :

- le trading réel et l'expérience officielle sont `DISABLED` ;
- le calcul M05 est désactivé dans l'application par défaut s'il n'existe pas d'adaptateur de sélection de marché de confiance injecté ;
- les routes d'ordre restent limitées aux listings et sessions explicitement enregistrés par l'application ;
- les providers live, credentials réseau et refresh implicite sont hors contrat ;
- en l'absence de snapshot M05 persistant, le résumé de portefeuille reste `UNAVAILABLE` et ne fabrique pas de NAV.

Une capacité runtime non prête est signalée par `enabled: false` et `RUNTIME_DEPENDENCY_NOT_READY`, au lieu d'être présentée comme vérifiée.

## Preuves exécutées

La validation offline et HTTP se trouve dans `backend/tests/integration/api/test_http_api.py`. Elle couvre liveness/readiness, authentification bearer, scopes fonds/comptes, chaînes Decimal, frontière loopback, problèmes RFC 9457, preview et mutations PAPER, idempotence persistante, reprise après redémarrage, OpenAPI protégé et audit structuré.

La démonstration traversante est isolée dans un répertoire temporaire et utilise HTTP ASGI réel :

```text
uv run capital api demo --json
```

Elle vérifie notamment `200` pour liveness, `401` sans bearer, `200` pour les lectures autorisées, `201` pour la soumission PAPER, le replay sur la même clé et l'annulation de nettoyage. Elle n'utilise ni réseau, ni base runtime du projet, ni credential persistant.

## Réserves M08

Le serveur de développement observé dans ce dépôt possède encore une base runtime `0005_corporate_actions`; la migration `0006_api_security` n'est pas appliquée automatiquement. Tant que l'administrateur ne l'applique pas explicitement et ne provisionne pas un principal, la readiness et l'authentification métier restent indisponibles. Cette indisponibilité est attendue et sûre, non une initialisation implicite.

M08 ne démarre ni M09, ni frontend, ni MCP, ni Hermes Agent, ni Strata, ni compte réel, ni expérience officielle, ni trading réel.
