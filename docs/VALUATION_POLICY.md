# Politique de valorisation versionnée

`ValuationPolicy` est immuable et est capturée dans chaque résultat. Son identité comprend `policy_id`, `version` et `algorithm_version`; elle porte la devise de base, la priorité de prix, les seuils de fraîcheur, le traitement stale, le dénominateur d'allocation et les hypothèses de liquidation.

La politique par défaut M05 est synthétique : priorité `CLOSE`, `LAST`, `MID`, `REFERENCE`; actions/ETF et FX tolèrent 24 heures, crypto une heure, avec stale signalé. `STALE` est un avertissement par défaut mais devient bloquant avec `StaleHandling.REJECT`.

Une politique n'invente ni parité FX, ni prix à zéro, ni taux fiscal. Les taux de liquidation sont des hypothèses de démonstration, jamais des frais M03 et jamais une exécution.

```mermaid
sequenceDiagram
  participant Q as Requête
  participant P as Politique v1
  participant D as Données synthétiques
  participant V as Valoriseur
  Q->>V: as_of + cutoff
  V->>P: sélection et fraîcheur
  V->>D: observations admissibles
  D-->>V: prix/FX ou issue
  V-->>Q: résultat qualifié
```
