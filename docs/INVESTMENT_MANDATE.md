# Mandat d'investissement

## Autorité

Le mandat est une décision du propriétaire de l'expérience. Il ne peut pas être modifié directement par l'agent financier. Une nouvelle version fait référence à la précédente et ne la réécrit pas.

```mermaid
flowchart TD
    M1[Mandat V1] --> M2[Mandat V2]
    M2 --> M3[Mandat V3]
    M1 -. décisions historiques .-> D1[Décisions de la période V1]
    M2 -. décisions historiques .-> D2[Décisions de la période V2]
```

## Contenu

`InvestmentMandate` conserve identifiant, version, date d'effet, autorité, objectif, style, horizon, univers, références de politiques, contraintes, permissions, restrictions et motif de modification.

Le style initial est `OPPORTUNISTIC_LONG_TERM`. Il indique une orientation long terme avec recherche d'opportunités, trading tactique et couverture possibles, sans obligation d'être investi en permanence. Il n'impose pas une stratégie automatique.

## Univers

L'univers peut inclure actions, ETF, cryptoactifs, REIT, ETC et ETN autorisés par la configuration. Cette permission n'est pas une autorisation finale d'achat : éligibilité, risque, liquidité, données et contraintes du futur broker restent nécessaires.

## Restrictions absolues

```mermaid
flowchart LR
    M[Mandat] --> R[Restrictions absolues]
    R --> P[Paper only]
    R --> N[No margin]
    R --> S[No direct short]
    R --> L[No direct leverage]
    R --> F[No futures/options]
    R --> D[No external deposits/withdrawals]
```

Le profil `AUTONOMOUS` ne peut pas activer ces capacités, modifier le ledger, la fiscalité, les limites, ses permissions, le code ou les benchmarks privés.

## Risque

`RiskPolicy` est versionnée et propose PRUDENT, BALANCED, DYNAMIC, AUTONOMOUS et CUSTOM. Les seuils de drawdown sont strictement croissants et servent à une future revue, jamais à une vente automatique en M02.

## ESG

`SustainabilityPolicy` sépare scores de préférence de -100 à +100 et exclusions strictes. Une exclusion stricte est prioritaire. Une donnée ESG absente reste inconnue et peut demander une revue.

## Coûts

`CostPolicy` conserve des hypothèses de commission, slippage et conversion en ratios Decimal. Elles sont expérimentales et ne sont pas les tarifs garantis d'un courtier.
