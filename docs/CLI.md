# Interface de commande

## Commande

```text
uv run capital --help
```

## Commandes M00–M02

```text
capital version
capital doctor
capital init
capital config validate
capital config show
capital db status
capital db upgrade
```

## Commandes diagnostiques M03

```text
capital ledger status --json
capital ledger accounts --fund-id FUND-...
capital ledger history --fund-id FUND-...
capital ledger replay --fund-id FUND-...
capital ledger trial-balance --fund-id FUND-...
capital ledger reservations --fund-id FUND-...
capital ledger reconcile --fund-id FUND-...
capital ledger verify --fund-id FUND-...
capital ledger backup --target PATH
capital ledger demo --json
```

`ledger status`, `accounts`, `history`, `replay`, `trial-balance`, `reservations`, `reconcile`, `verify` et `backup` sont des outils de lecture/diagnostic ; `backup` écrit seulement la cible locale explicitement indiquée. `ledger demo` est la seule commande de démonstration qui crée une base, et elle utilise une base temporaire synthétique isolée. Elle ne sélectionne pas le fonds officiel.

Les commandes acceptent `--project-root`, `--environment` et, lorsque pertinent, `--json`. Les identifiants de fonds doivent être fournis explicitement ; aucune sélection implicite n'est autorisée.

## Commandes diagnostiques M04

```text
capital broker demo --json
```

`broker demo` crée une base temporaire isolée, soumet un ordre PAPER synthétique, consomme une observation offline et vérifie la réconciliation broker/ledger. Il ne sélectionne jamais une base runtime et ne contacte aucun réseau.

## Commandes diagnostiques M05

```text
capital valuation demo --scenario multi-asset --json
capital valuation demo --scenario cash-only --json
capital valuation demo --scenario missing-data --json
capital valuation demo --scenario fx-loss --json
capital valuation reconcile --fund-id FUND-... --upto-revision 7 --json
```

`valuation demo` reste en mémoire et synthétique; `--output` écrit seulement le JSON demandé vers une cible locale. `valuation reconcile` lit une révision M03 cohérente via l'adaptateur read-only et ne crée aucune réservation, position, écriture, exécution ou mouvement. La persistance historique éventuelle utilise uniquement `valuation_snapshots`/`valuation_evidence` et est insert-only.

## Effets

- `version` : lecture seule ;
- `doctor` : lecture seule et vérification non destructive ;
- `config validate` : lecture seule ;
- `config show` : lecture seule, sans secrets ;
- `init` : crée les répertoires de l'environnement choisi et applique les migrations ;
- `db status` : lecture seule, ne crée pas de base ;
- `db upgrade` : applique explicitement les migrations ;
- `ledger status` : lecture seule, ne crée pas de ledger ;
- `ledger reconcile`/`verify` : lecture seule, ne corrigent jamais l'historique ;
- `ledger backup` : copie SQLite vérifiée vers une cible locale choisie.

`experiment` nécessite `--confirm-experiment` pour `init` et `db upgrade`. Aucun agent, service, broker ou portefeuille officiel n'est lancé.

## Codes de sortie

- `0` : commande réussie ;
- `1` : diagnostic ou vérification signale un état non prêt ;
- `2` : erreur d'entrée, de configuration ou d'exécution attendue.

## Sortie JSON

## Commandes M06.1 — readiness opérationnelle

```text
capital market demo --scenario reference --json
capital market demo --scenario stale-data --json
capital market demo --scenario provider-correction --json
capital market demo --scenario broker-integration --json
capital market calendar --venue XPAR --source auto --json
capital market probe --provider kraken.public --symbol XBT/USD --confirm-network --json
```

Les scénarios M06.1 sont temporaires, synthétiques et offline. `stale-data` démontre le refus d'une donnée trop ancienne; `provider-correction` démontre les révisions append-only; `broker-integration` s'arrête à la qualification M04 et ne soumet aucun ordre. Le scénario `reference` conserve NAV `10505 EUR`, résultat `505 EUR` et rendement `0.0505`.

`market probe` est la seule commande qui peut tenter une requête publique: elle exige `--confirm-network`, `HC_ENABLE_NETWORK_PROVIDERS=true`, n'utilise aucune credential et limite l'invocation à une requête. L'activation est donc temporaire par processus; `health` ne sonde jamais. Une réponse réussie reste `LIVE_ATTEMPTED_NOT_VERIFIED` tant que les conditions et une preuve live durable ne sont pas qualifiées.

`market calendar --source auto` préfère la bibliothèque `exchange_calendars`; `--source library` échoue si elle n'est pas disponible; `--source local` force l'approximation déterministe. Aucun calendrier ne contourne la garde M04.

Les commandes de statut peuvent produire un JSON destiné aux scripts. Le contenu doit refléter les résultats réellement constatés et non des valeurs prédéterminées. Les montants sont sérialisés comme chaînes, jamais via des floats.
