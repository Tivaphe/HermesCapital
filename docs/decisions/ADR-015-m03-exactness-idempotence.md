# ADR-015 — Exactitude, idempotence et atomicité M03

- **Statut :** accepté pour M03
- **Date :** 2026-12-20

## Décision

Le calcul métier réutilise `Decimal`, les identifiants, l'horloge injectable, l'engine SQLite, SQLAlchemy et Alembic existants. Les montants autoritaires sont encodés en texte décimal contrôlé par l'application ; aucune colonne `REAL` ne reçoit de valeur financière M03.

Chaque commande possède une clé d'idempotence persistée avec le hash canonique de son payload. Une répétition identique est un replay ; une clé utilisée pour une commande différente est un conflit. Chaque écriture utilise une transaction SQLite `BEGIN IMMEDIATE` et les tests injectent des pannes avant commit.

## Conséquences

Les nombres restent exacts et les exécutions dupliquées n'ajoutent pas de mouvements. SQLite reste adapté au laboratoire local à condition de limiter la concurrence à des writers sérialisés et de vérifier les sauvegardes/restaurations.
