# Préparation d'une migration GitHub future

## Statut

Ce document prépare une publication éventuelle décidée par le propriétaire. Il n'a créé aucun dépôt distant, n'a utilisé aucune authentification, n'a effectué aucun push et n'a créé aucun commit automatiquement.

## Avant toute publication

1. Décider explicitement le nom du dépôt, sa visibilité, les collaborateurs, la licence éventuelle et la politique de secrets.
2. Vérifier manuellement l'arbre avec `git status --short --ignored` et une recherche de secrets adaptée à l'environnement choisi.
3. Décider si les archives historiques `HermesCapital-M02-source.zip`, `HermesCapital-M03-source.zip` et leurs checksums doivent être conservées hors Git ; elles sont actuellement des artefacts du workspace et sont ignorées pour une future publication.
4. Vérifier que les fichiers runtime, bases et outputs ne sont pas nécessaires à la reconstruction ; seuls les fixtures/contrats synthétiques versionnés doivent rester.
5. Obtenir une décision séparée sur une licence. Aucune licence open source n'est ajoutée par l'agent.
6. Effectuer un premier commit manuellement par le propriétaire ou une personne autorisée, après revue du diff et des fichiers ignorés.

## Exclusions obligatoires

`.gitignore` exclut notamment :

- `.env`, variantes locales, tokens, clés, certificats et credentials ;
- `runtime/`, bases `SQLite`/`DB`, fichiers `-wal` et `-shm` ;
- logs, traces, dumps, journaux JSONL et fichiers PID ;
- `.venv`, environnements, caches Python/pytest/mypy/Ruff, `node_modules`, sorties frontend ;
- `dist/`, `build/`, `coverage/`, `out/`, rapports et outputs générés ;
- archives `zip`, `tar`, `gz`, `7z`, backups et checksums d'artefacts générés.

Les fichiers de documentation, code source, migrations, tests, fixtures synthétiques et contrats JSON ne sont pas des outputs générés et restent versionnables.

## Contrôle avant premier commit

```text
git status --short --ignored
git diff --check
git ls-files --others --exclude-standard
find . -type f -not -path './.git/*' -not -path './.venv/*' -print
```

Les commandes ci-dessus sont des contrôles locaux ; elles ne publient rien. Il faut arrêter la procédure si un secret, une base, un log personnel ou une archive générée apparaît dans la liste non ignorée.

## Après décision de publication

Le propriétaire choisit et exécute lui-même le fournisseur, l'authentification, la création du dépôt distant, le commit, le push, les règles de protection, les secrets CI et la licence. L'agent ne doit pas inventer d'URL, de clé ou d'identité et ne doit pas prétendre à une réception ou une livraison.

## Reproductibilité

La reconstruction locale doit utiliser `pyproject.toml`, `uv.lock`, Python 3.13, les migrations Alembic et les fixtures synthétiques. Les tests par défaut restent offline et ne dépendent d'aucune donnée financière réelle.
