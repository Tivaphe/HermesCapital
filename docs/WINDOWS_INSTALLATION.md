# Installation Windows 11

## Statut

Cette procédure est préparée pour la cible Windows 11, mais elle n'a pas été exécutée dans un environnement Windows natif pendant M02.5/M03. Toute ligne marquée comme cible reste à vérifier sur la machine du propriétaire.

## Installation propre sous `D:\HermesCapital`

Ouvrir PowerShell dans un terminal utilisateur autorisé :

```powershell
Set-Location D:\HermesCapital
py -3.13 --version
uv --version
uv venv --python 3.13
uv sync
```

Le dépôt doit être copié ou extrait dans `D:\HermesCapital` avant `uv sync`. Ne pas copier `.venv`, `runtime`, les caches, les bases ou les journaux depuis une autre machine.

## Validation hors ligne

```powershell
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy backend/src
uv run capital version --json
uv run capital config validate
uv run capital doctor --json
uv run capital db status --json
```

Pour une base de développement explicitement choisie :

```powershell
uv run capital init --environment development
```

`experiment` demande une confirmation explicite et ne doit pas être initialisé pour valider le code.

## Chemins et encodage

- Les chemins applicatifs utilisent `pathlib` ; ne pas remplacer les chemins par des chaînes concaténées avec `/` ou `\\`.
- Les fichiers texte du projet sont UTF-8.
- La configuration et les dates sont indépendantes de la locale Windows.
- Les dates métier sont stockées en UTC ; `Europe/Paris` reste une timezone d'affichage/configuration.
- SQLite est ouvert par SQLAlchemy avec le chemin absolu de la base et les foreign keys activées par connexion.

## Validation M03 du ledger

Après extraction propre et `uv sync`, sur une base de test explicitement choisie :

```powershell
uv run pytest -q backend/tests/unit/accounting
uv run pytest -q backend/tests/financial/accounting
uv run pytest -q backend/tests/integration/accounting
uv run pytest -q backend/tests/security/accounting
uv run pytest -q backend/tests/regression/accounting
uv run capital ledger demo --json
```

La commande `ledger demo` doit rester synthétique, isolée et sans compte officiel. Les identifiants `--fund-id` des autres diagnostics doivent être fournis explicitement. Ne pas utiliser une base runtime personnelle comme fixture.

Ces commandes sont une procédure cible : elles sont **NOT_TESTED** sous Windows natif dans ce workspace Linux. Un résultat Linux ne constitue pas une validation Windows.

## Limites de cette procédure

- PowerShell, le verrouillage de fichiers Windows et la rotation de logs n'ont pas été validés nativement ici.
- Le comportement de `uv` dépend de son installation Windows locale.
- Il faut exécuter la suite complète après extraction avant toute utilisation du runtime.
- Ne pas lancer de service Windows, tâche planifiée, broker ou expérience officielle dans le cadre de cette installation.
- Ne pas considérer `/home/user/HermesCapital` comme une copie de `D:\HermesCapital`.
