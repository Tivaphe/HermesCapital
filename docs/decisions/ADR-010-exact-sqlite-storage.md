# ADR-010 — Stratégie de stockage exact dans SQLite

- **Statut :** décision de conception, implémentation reportée à M03
- **Date :** 2026-12-20

## Contexte

SQLite ne garantit pas une arithmétique décimale exacte simplement parce qu'une colonne est déclarée `NUMERIC`. Le domaine M02 utilise Decimal et le ledger M03 devra conserver cette exactitude.

## Décision proposée

Stocker les montants et taux autoritaires sous forme de chaînes décimales canoniques dans des colonnes `TEXT` contrôlées par l'application, ou sous forme d'entiers mis à l'échelle lorsque l'échelle est définitivement attachée à l'attribut. Le choix final par table sera arrêté pendant M03, avec contraintes et tests de round-trip.

Les colonnes SQLite `REAL` sont exclues pour les valeurs financières faisant autorité. La base ne sera pas utilisée pour effectuer des calculs financiers approximatifs.

## Alternatives

- `REAL` : rejeté pour les montants ;
- `NUMERIC` SQLite seul : insuffisant sans contrôle applicatif ;
- entier mis à l'échelle partout : précis mais difficile pour devises, crypto et calculs intermédiaires ;
- texte Decimal : flexible et exact, mais nécessite validation et indexation adaptées.

## Conséquences

La stratégie est plus explicite et impose des adaptateurs de persistance. M03 devra choisir le schéma final, documenter l'échelle et tester les migrations sans perte.
