# Rapport M02.5 — Continuité et portabilité

## Statut

**Checkpoint réalisé ; développement M03 autorisé sous réserves de portabilité documentées.**

Le projet existant a été inspecté sans déplacement, suppression, réinitialisation Git ou modification d'une copie extérieure.

## Situation observée

- racine : `/home/user/HermesCapital` ;
- OS : Debian GNU/Linux 13, noyau Linux 6.1.190+, x86_64 ;
- Python : 3.13.18 ;
- uv : 0.14.0 ;
- SQLite : 3.46.1 ;
- Git : dépôt présent sur `main`, sans commit ; les fichiers du projet sont non suivis dans cette copie ;
- WSL : `UNKNOWN` / non identifié ;
- conteneur : `UNKNOWN` / non identifié ;
- caractère distant : `UNKNOWN` depuis les seuls contrôles locaux ;
- persistance durable : `UNKNOWN`, non garantie ;
- Windows natif : non disponible dans cet environnement (`pwsh`, `powershell` et `wine` absents).

Aucune adresse réseau, variable d'environnement, credential, donnée personnelle ou répertoire sans rapport avec le projet n'a été inspecté.

## Continuité M00–M02

La suite M02 antérieure est conservée. Les interfaces M01 réutilisées par M03 comprennent :

- domaine `Money`, `Currency`, `Quantity` et `ExchangeRate` ;
- instruments, listings, comptes, positions, fonds, expériences et mandats ;
- clock injectable (`Clock`, `FrozenClock`, `SystemClock`) ;
- identifiants métier et exceptions ;
- moteur SQLAlchemy SQLite, sessions et health checks ;
- Alembic et migration `0001_initial` ;
- configuration typée et CLI `capital`.

Les tests M02 ont été relancés avant M03 pendant le checkpoint : **136 passed**.

## Archive source

Archive créée : `HermesCapital-M02-source.zip`

- emplacement : `/home/user/HermesCapital/HermesCapital-M02-source.zip` ;
- taille : 210521 octets ;
- fichiers inclus : 275 fichiers source/documentation ;
- SHA-256 : `aafd1645926a1425aec2730649de95266bdb519639f7a7c5f215d995d71bd51f` ;
- manifeste interne : `ARCHIVE_MANIFEST.txt` ;
- vérification ZIP/CRC : réussie ;
- export via le viewer : supporté lorsque l'interface propose le téléchargement ;
- réception par le propriétaire : non confirmée ;
- durabilité hors workspace : non garantie.

La sélection est explicite et exclut `.venv`, `.env`, `runtime`, bases, logs, caches, `__pycache__`, `node_modules`, archives générées, liens symboliques, métadonnées Git privées et secrets détectables par nom. `.env.example` a été inspecté et ne contient pas de secret.

## Portabilité Windows

La procédure d'installation sous `D:\HermesCapital` est documentée dans `docs/WINDOWS_INSTALLATION.md`. Les points sensibles sont `pathlib`, les chemins absolus SQLite, l'encodage UTF-8, `zoneinfo`/`tzdata`, les verrous et la rotation de logs, ainsi que les scripts PowerShell.

La compatibilité de conception est documentée dans `docs/PORTABILITY.md`. L'exécution Windows native reste **NOT_TESTED** et ne doit pas être présentée comme validée.

## Condition de continuation

Le code source existant est présent et un checkpoint récupérable a été créé et rendu présentable dans le workspace. La suite cœur M02 passe. Aucun prérequis comptable fondamental n'est bloquant pour commencer M03.

La persistance durable et la réception effective de l'archive restent inconnues ; elles doivent être rappelées dans le rapport M03 final. M03 peut donc commencer dans ce sandbox, sans prétendre que le sandbox constitue une sauvegarde durable.
