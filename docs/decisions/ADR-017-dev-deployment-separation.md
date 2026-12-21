# ADR-017 — Séparer développement multiplateforme et déploiement

- **Statut :** accepté pour M03/M04
- **Date :** 2026-12-20
- **Décideur :** propriétaire du projet
- **Portée :** chemins, runtime, secrets, migrations et publication future

## Contexte

Hermes Capital est développé dans `/home/user/HermesCapital` sous Linux. Une cible Windows `D:\HermesCapital` est documentée mais n'est pas cette copie et n'a pas été exécutée dans la validation courante. Confondre ces deux contextes ferait croire à tort qu'un test Linux valide Windows, un service système ou un déploiement.

Le projet doit rester portable avec Python 3.13, `pathlib`, UTF-8, UTC et identifiants IANA. Il doit également être publiable plus tard sans inclure secrets, bases runtime, logs, caches, environnements ou archives générées.

## Décision

1. **Développement** : le code et la documentation sont testés depuis la copie source, avec `.venv`, fixtures synthétiques/offline et bases temporaires. Linux/WSL est un contexte de développement autorisé.
2. **Déploiement** : toute installation Windows, service OS, compte de service, répertoire runtime, secret, backup externe ou publication est une décision séparée et doit être testée explicitement sur sa cible.
3. **Chemins** : le code utilise `pathlib` et des options de projet/environnement ; aucun chemin `/home/...` ou `D:\...` n'est une constante métier.
4. **Données** : les runtime databases, WAL/SHM, logs, caches, archives, outputs et secrets restent hors versionnage. Les fixtures et contrats JSON synthétiques sont versionnés.
5. **Contrats** : les frontières inter-processus utilisent des contrats JSON versionnés, nombres financiers en chaînes `Decimal`, timestamps UTC et timezones IANA.
6. **Migrations** : une migration Alembic appliquée reste immuable ; le déploiement futur devra prévoir upgrade, backup, vérification et rollback documentaire sans réécrire l'historique.
7. **Publication** : aucune création de dépôt distant, authentification, push, commit automatique ou licence n'est implicite dans cette décision.

## Conséquences

### Positives

- les tests offline restent rapides et reproductibles ;
- l'absence de compatibilité Windows non testée est visible ;
- les secrets et données du propriétaire ne sont pas nécessaires au développement ;
- un futur déploiement peut choisir ses permissions et sa rétention sans contaminer le source ;
- la migration GitHub est préparée sans publier quoi que ce soit.

### Négatives

- une validation Windows/PowerShell et un déploiement réel restent à planifier ;
- il faut maintenir deux checklists, développement et déploiement ;
- les archives du workspace ne constituent pas une sauvegarde externe.

## Hors décision

Cette ADR n'autorise ni broker réel, ni données live, ni cloud financier, ni service Windows, ni dépôt GitHub, ni licence open source. M05 a été autorisé séparément et clôturé en synthétique; M06 et le déploiement réel restent interdits.
