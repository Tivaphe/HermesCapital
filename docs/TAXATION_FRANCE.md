# Fiscalité française simulée

## Avertissement

Ce document définit une architecture de simulation, pas un avis fiscal. Les règles, taux, abattements, formulaires et dates doivent être vérifiés auprès de sources officielles et d'un professionnel compétent avant toute utilisation interprétative. Aucun taux juridique ne doit être traité comme définitif sans une version, une source et une date de validation.

## Périmètre cible

La simulation pourra distinguer :

- compte-titres ordinaire ;
- revenus de capitaux mobiliers ;
- plus-values et moins-values de cession ;
- dividendes ;
- frais associés ;
- crypto-actifs et événements imposables selon le cadre applicable ;
- conversions de devise ;
- événements non imposables ou reportables ;
- année fiscale et période de détention.

## Principes d'implémentation

1. Les règles fiscales sont des paramètres versionnés, non des constantes cachées dans le code.
2. Chaque résultat fiscal référence la règle utilisée, sa juridiction, sa période de validité et sa source.
3. Une règle incertaine est marquée `unvalidated` et ne produit pas de résultat présenté comme définitif.
4. La simulation fiscale est séparée de la performance économique.
5. Une correction crée un nouvel événement et ne réécrit pas l'historique.
6. Les conversions et frais sont tracés séparément pour éviter les doubles comptes.

## Modèle d'état

```text
TaxRuleSet
├── jurisdiction
├── effective_from
├── effective_to
├── source_reference
├── validation_status
└── parameters
```

Les calculs devront conserver un snapshot du `TaxRuleSet` utilisé afin de rester reproductibles lorsque la réglementation change.

## Cas non décidés

Le traitement exact des opérations crypto, des produits complexes, des pertes reportables et des conventions de change reste à définir dans un jalon dédié. L'agent ne doit pas combler ces lacunes par une supposition.

## État M00

Aucun calcul fiscal n'est implémenté. La configuration indique une intention de simulation `FR` avec validation obligatoire, mais ne constitue pas une validation juridique.
