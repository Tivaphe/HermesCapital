# Frontend M09 — Hermes Capital

Dashboard React, TypeScript et Vite en français. L'état actuel est `AUTHORIZED / IN_PROGRESS`; il couvre uniquement les pages P0 en lecture seule.

## Démarrage

```bash
npm ci
npm run dev
```

Vite sert l'interface sur le port `5173` et relaie les appels `/api` et `/health` à l'API locale `127.0.0.1:8766`. Pour un backend sur une autre adresse, définir `HC_API_PROXY_TARGET` dans l'environnement du processus Vite. Le navigateur n'appelle jamais `localhost` directement : il ne voit que des URLs same-origin.

Le serveur M08 doit être démarré séparément. Il n'applique aucune migration automatiquement et ne crée aucun principal. Le passage de la démo au mode API nécessite un bearer provisionné explicitement par l'administrateur et les scopes de lecture correspondants. Le bearer est conservé dans `sessionStorage` uniquement.

## Vérification

```bash
npm test
npm run build
npm audit --audit-level=moderate
```

Les tests UI vérifient le mode démo étiqueté, la navigation/recherche, la connexion avec un bearer de session et l'absence de fallback silencieux après une erreur d'authentification. Par défaut, l'écran affiche des données synthétiques fictives, signalées par un bandeau persistant.

## Limites M09 initiales

- aucune mutation financière ni commande d'ordre ;
- aucun accès SQLite depuis le navigateur ;
- aucune estimation ou recalcul frontend de NAV, rendement ou prix ;
- une courbe réelle n'est affichée qu'à partir de snapshots M05 persistés ;
- aucune donnée réelle, provider live ou portefeuille officiel n'est inclus ;
- interface et assets conçus pour rester utilisables sans charger de polices ou graphiques depuis un CDN.

Voir le périmètre et les réserves dans [`../docs/milestones/M09-frontend-initial.md`](../docs/milestones/M09-frontend-initial.md) et la direction visuelle dans [`../docs/DASHBOARD_DESIGN.md`](../docs/DASHBOARD_DESIGN.md).
