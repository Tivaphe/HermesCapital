# Benchmarks et évaluation indépendante

## Objectif

Évaluer l'agent sans lui permettre de choisir la métrique, de modifier le benchmark ou de voir des résultats privés susceptibles de biaiser ses décisions.

## Témoins prévus

- liquidités ;
- allocation passive fixe ;
- portefeuille diversifié de référence ;
- réplication d'un indice lorsque les données le permettent ;
- stratégie simple documentée ;
- shadow funds avec règles préenregistrées.

La liste exacte, les dates et les coûts doivent être figés avant une expérience officielle.

## Mesures

Rendement total, rendement après frais, volatilité, drawdown, maximum drawdown, ratio de Sharpe/Sortino/Calmar, rotation, exposition, concentration, turnover, stabilité de stratégie, qualité des décisions et coûts d'inférence.

## Protocole

1. enregistrer les règles et la version du moteur ;
2. enregistrer le calendrier et les données accessibles ;
3. ne jamais utiliser de données futures ;
4. comparer sur la même devise et la même période ;
5. rapporter les données manquantes ;
6. publier les limites et intervalles d'incertitude ;
7. conserver une copie privée non modifiable par l'agent.

## Confidentialité interne

Les résultats privés de l'observateur sont séparés et ne sont pas exposés à l'agent par défaut. Une expérience peut prévoir une rétroaction contrôlée, mais celle-ci est un événement de protocole, pas un accès libre.

## État M00

Aucun benchmark n'est calculé ; seuls la documentation et les répertoires réservés existent.
