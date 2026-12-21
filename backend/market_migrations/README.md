# Migrations M06

La chaîne M06 est indépendante de `backend/migrations` et de `capital.sqlite3`.

- tête: `market_0001_initial`;
- implémentation: `hermes_capital.infrastructure.market_database.migrations`;
- base cible: `runtime/<environment>/databases/market.sqlite3`;
- commande: `capital market db upgrade`;
- idempotence: `CREATE TABLE IF NOT EXISTS` et réexécution vérifiée;
- aucune migration M06 ne modifie les tables capital.

Le format SQLite est volontairement local et offline. Une future migration doit rester additive, conserver les révisions d'observation et ne jamais remplacer une correction par un `UPDATE` destructif de l'historique.
