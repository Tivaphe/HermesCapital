# M09 — Tableau de bord initial

## Autorisation et état

- **Autorisation propriétaire :** accordée explicitement le 21 décembre 2026.
- **État :** `AUTHORIZED / IN_PROGRESS`.
- **Périmètre initial :** interface locale en français, lecture seule, pour l'environnement synthétique/PAPER.
- **Source de vérité :** API HTTP M08 ; le navigateur ne lit jamais SQLite et ne recalcule aucune valeur financière.

## Livrable M09 initial

- application React + TypeScript + Vite, servie en local ;
- vue d'ensemble, portefeuille, transactions, allocation, historique de performance, configuration du fonds et santé des services ;
- thème sombre, navigation compacte, responsive, états de chargement/absence/erreur ;
- mode de démonstration clairement identifié, utilisant exclusivement des valeurs fictives ;
- connexion à l'API M08 via les routes versionnées existantes, bearer conservé dans `sessionStorage` pour la session ;
- proxy Vite same-origin vers l'API locale pour le développement et le preview ;
- export CSV client limité aux transactions déjà reçues et affichées ;
- aucun font, chart provider ou autre actif distant requis pour le rendu.

## Garde-fous

- M03 reste l'autorité du ledger, M05 celle des snapshots et M06 celle des observations ;
- toutes les commandes financières sont absentes de cette première interface ;
- aucune soumission, annulation ou preview d'ordre, aucun calcul de valorisation, aucun refresh provider ;
- aucun token dans une URL, `localStorage`, les exports ou les journaux ;
- sans snapshots M05, aucune courbe réelle n'est fabriquée ; sans allocations persistées, aucune allocation de démonstration ne remplace les données API ;
- les chiffres de démonstration portent un bandeau persistant indiquant explicitement leur caractère fictif.

## Hors périmètre

Le centre de contrôle IA, journal de gestion, risque/hedging, fiscalité, benchmarks, watchlist, intelligence économique, mémoire, Learning Lab, Strategy Lab et dialogue sont reportés. Aucun broker réel, provider live, compte réel, expérience officielle, worker permanent ou trading réel n'est introduit.

## Vérification en cours

- `npm test` : 4 tests UI passent — mode démo explicite, navigation/recherche, dataset API authentifié mocké et bearer limité à la session, absence de fallback après échec d'authentification.
- `npm run build` : TypeScript strict et production Vite passent.
- `npm audit --audit-level=moderate` : aucun avis vulnérable dans l'arbre installé.
- le serveur de preview accepte un hôte Arena `.e2b.app` et refuse un hôte arbitraire.

Les tests API M08 existants restent la preuve backend. Une revue visuelle dans un navigateur et l'accès API authentifié de bout en bout contre un serveur M08 configuré restent à exécuter avant clôture du jalon.
