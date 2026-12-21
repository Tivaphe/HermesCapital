# Configuration

## Sources autorisées

La configuration est chargée dans cet ordre :

1. valeurs par défaut du code ;
2. `config/defaults/application.yaml` et `config/defaults/fund.yaml` ;
3. variables `HC_*` explicitement allowlistées ;
4. argument CLI `--environment` ou `--project-root`.

Les fichiers `.env` extérieurs ne sont pas chargés automatiquement. Les variables inconnues sont ignorées par le modèle mais ne doivent pas servir à contourner une règle de sécurité.

## Environnements

- `development` est le défaut sûr ;
- `test` est destiné aux tests isolés ;
- `experiment` doit être sélectionné explicitement et exige une confirmation pour l'initialisation.

Le choix d'un environnement ne supprime, ne déplace et ne réinitialise aucune donnée existante.

## Variables HC_* prises en charge

| Variable | Rôle |
|---|---|
| `HC_ENVIRONMENT` | `development`, `test` ou `experiment` |
| `HC_RUNTIME_DIR` | racine runtime relative ou absolue |
| `HC_CORE_HOST` | adresse loopback du core |
| `HC_CORE_PORT` | port du core |
| `HC_OBSERVER_HOST` | adresse loopback de l'observateur |
| `HC_OBSERVER_PORT` | port de l'observateur |
| `HC_STRATA_URL` | endpoint Strata local |
| `HC_ENABLE_NETWORK_PROVIDERS` | activation explicite de fournisseurs réseau |
| `HC_ENABLE_AGENT` | activation future de l'agent |

Les hôtes sont limités au loopback au M01. Les paramètres du fonds restent dans YAML et sont validés par Pydantic ; un mode différent de `paper` est refusé.

## Inspection

```powershell
uv run capital config validate
uv run capital config show
```

`config show` est une vue non secrète. Une valeur sensible ne doit jamais être ajoutée à cette sortie.

## Adaptation vers le domaine

M02 fournit `services/domain_configuration.py`. Il transforme explicitement une configuration M01 validée en un graphe de domaine en mémoire, avec statut `DRAFT`, identifiants fournis ou générés et timestamp fourni par l'appelant. Cet adaptateur ne charge pas directement le YAML dans le domaine et n'écrit aucune base.

## État M02

La configuration applicative et celle du fonds sont validées. Les paramètres métier critiques peuvent alimenter les objets M02 sans créer de fonds officiel. Les contrôles financiers complets et la persistance restent réservés aux jalons suivants.
