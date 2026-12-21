# Portabilité et continuité

## Séparation développement / déploiement

Le développement multiplateforme et le déploiement sont deux décisions distinctes :

- le développement utilise une copie source, `.venv`, des fixtures synthétiques et des bases temporaires ;
- le déploiement futur devra choisir explicitement une machine, un compte de service, des permissions OS, un répertoire runtime, des secrets hors dépôt, une politique de migration et une destination de sauvegarde ;
- aucun chemin de développement (`/home/user/HermesCapital` ou `D:\HermesCapital`) n'est une destination de production par défaut ;
- les contrats JSON versionnés et les timestamps UTC/IANA sont la frontière de portabilité, pas une promesse de compatibilité non testée.

Cette séparation est formalisée dans `docs/decisions/ADR-017-dev-deployment-separation.md`.

## Environnement observé

- système observé : Debian GNU/Linux 13, noyau Linux 6.1.190+, x86_64 ;
- Python : 3.13.18 ;
- SQLite Python/CLI observé dans les validations précédentes : 3.46.1 ;
- racine : `/home/user/HermesCapital` ;
- environnement dédié présent : `.venv/` ;
- développement Linux autorisé ;
- Windows natif, PowerShell, WSL effectif, verrouillage Windows et services système : `NOT_TESTED` dans cette séquence ;
- dépôt Git local présent sans publication distante ;
- persistance durable hors workspace : inconnue/non garantie.

Ces observations décrivent la copie Linux, pas l'ordinateur Windows du propriétaire.

## Compatibilité préparée

- `pathlib` est utilisé pour les chemins et aucun chemin Windows n'est codé dans le domaine ;
- les fichiers texte sont lus/écrits en UTF-8 explicite ;
- les montants, prix, spreads, slippage, commissions et quantités autoritaires utilisent `Decimal` puis du texte SQLite/JSON ;
- les timestamps sont timezone-aware, canoniques en UTC, et les sessions conservent un identifiant IANA ;
- l'horloge M01 est injectable ;
- SQLite configure WAL, foreign keys et busy timeout par connexion ;
- les tests utilisent des répertoires temporaires ;
- `pyproject.toml` et `uv.lock` déclarent Python 3.13 ;
- le broker M04 et le ledger M03 partagent une transaction et ne dépendent d'aucun service réseau.

Ces éléments préparent la portabilité mais ne remplacent pas une exécution réelle sur chaque plateforme cible.

## Migrations et runtime

Les migrations sont monotones : `0001_initial` et `0002_accounting` sont historiques, `0003_broker` ajoute le schéma M04 et `0004_valuation` le schéma M05 dérivé. Une base runtime est créée uniquement par l'environnement explicitement choisi et n'est jamais copiée dans le source. Les fichiers `-wal` et `-shm` restent avec leur base runtime et sont exclus des exports.

## Préservation et export

`.gitignore` et `docs/GITHUB_MIGRATION.md` excluent secrets, `.env`, données runtime, SQLite, WAL/SHM, logs, caches, environnements, sorties et archives générées. Les fixtures et contrats synthétiques versionnés font exception de façon explicite.

Les archives historiques présentes dans le workspace sont conservées mais ne doivent pas être ajoutées à une future publication. Une archive locale et son checksum prouvent l'intégrité du fichier produit, pas sa durabilité externe, son export effectif ou sa réception par le propriétaire.

## Procédure de reprise

1. Copier/exporter le source vers une destination durable choisie par le propriétaire.
2. Vérifier les checksums des archives éventuelles.
3. Recréer `.venv` avec Python 3.13 (`uv venv --python 3.13`), puis `uv sync`.
4. Exécuter les tests et contrôles Linux avant toute migration runtime.
5. Créer un environnement de développement séparé avec `capital init --environment development`.
6. Pour un déploiement futur, obtenir une décision propriétaire séparée sur OS, permissions, secrets, service, sauvegardes et rollback.
7. Ne jamais restaurer automatiquement une base runtime dans le source ni écraser une autre copie du projet.
