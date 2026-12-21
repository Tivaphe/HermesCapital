# ADR-005 — SQLite et Alembic pour le socle

- **Statut :** accepté pour M01
- **Date :** 2026-12-20

## Contexte

Le socle doit fonctionner localement sans Docker, PostgreSQL, Redis ou service externe. Il doit tout de même disposer de transactions, de foreign keys, d'un journal WAL et de migrations reproductibles.

## Décision

Utiliser SQLite en mode WAL avec SQLAlchemy 2.x pour l'accès et Alembic comme source de vérité des migrations. M01 ne crée que des tables techniques ; le registre financier est réservé à M03.

## Conséquences

- installation et sauvegarde simples ;
- tests isolables par fichier temporaire ;
- limites connues de SQLite à documenter ;
- migrations explicites ;
- aucune utilisation de `create_all` comme remplacement de migration ;
- séparation ultérieure possible des bases capital, market, research et telemetry.
