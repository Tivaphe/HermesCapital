# Précision financière

## Décision M02

Tous les montants, prix, quantités, taux, frais et pourcentages métier sont représentés par `Decimal`. Les `float`, `bool`, NaN, sNaN et infinis sont refusés dans les primitives financières.

Le contexte global de `decimal` n'est jamais modifié par l'import d'un module. Les opérations arithmétiques utilisent un contexte local de 50 chiffres significatifs. Une opération de domaine ne dépend donc pas accidentellement de la précision globale de l'appelant.

## Trois niveaux

1. **Stockage** : la valeur Decimal reçue est conservée sans arrondi implicite.
2. **Calcul** : les opérations utilisent `calculation_context()` et les helpers `decimal_add`, `decimal_subtract`, `decimal_multiply`, `decimal_divide`.
3. **Frontière métier** : `quantize_decimal` applique un quantum et une politique explicites.

## Arrondis

Les politiques disponibles sont :

- `ROUND_HALF_EVEN` (`HALF_EVEN`) ;
- `ROUND_HALF_UP` (`HALF_UP`) ;
- `ROUND_DOWN` (`DOWN`).

M02 ne choisit pas de règle fiscale ou de règlement universelle. Le quantum doit être fourni par la règle métier concernée.

## Devises

Le registre donne les décimales standard de règlement, mais cette métadonnée ne force pas l'arrondi d'un calcul intermédiaire. EUR/USD/GBP ont deux décimales standard, JPY/KRW zéro, KWD trois.

## Quantités

`Quantity` accepte les fractions très fines. `InstrumentListing.validate_quantity` applique ensuite le minimum, le pas et l'autorisation de fractionnement. Le contrôle utilise le reste Decimal ; il ne déduit pas un pas à partir d'un simple nombre de décimales.

## Pourcentages et taux

- `Percentage.from_percent("10")` donne le ratio `0.10` et est borné à 0–100 % ;
- `Rate.from_ratio("0.0010")` représente 0,10 % et peut dépasser 100 % si un futur domaine l'autorise ;
- `BasisPoints.from_ratio("0.0015")` donne 15 points de base.

Les résultats de performance futurs ne seront pas limités au même objet que les limites de risque.

## Cotations secondaires

`QuoteUnit` sépare le code affiché de la devise normalisée. Une cotation `1250 GBp` utilise un multiplicateur `0.01` et devient `12.50 GBP` sans facteur 100 implicite.

## Sérialisation

Les Decimal sont sérialisés sous forme de chaînes (`"10000.00"`, `"1E-8"` lorsqu'une valeur exponentielle est conservée). Aucun passage par float n'est autorisé. Le choix d'un stockage SQLite exact est documenté dans ADR-010.
