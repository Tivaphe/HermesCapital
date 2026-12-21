# Valorisation de portefeuille M05

M05 calcule une valeur économique synthétique, déterministe et auditable à une date UTC explicite. Le domaine est indépendant de SQLAlchemy; le service reçoit une requête, un `AccountingSnapshot` M03 cohérent, des observations `Price`/`FxObservation` et une `ValuationPolicy` immuable.

## Frontière d'autorité

M03 reste l'unique autorité pour le capital, le cash, les réservations, les quantités, les coûts, les frais et les résultats déjà comptabilisés. M05 ne poste rien, ne crée pas de position parallèle et n'interprète pas une réservation comme une vente exécutée. Les observations sont synthétiques et ne proviennent d'aucun fournisseur live.

```mermaid
flowchart LR
  Q[ValuationQuery] --> S[ValuationService]
  L[M03 replay cohérent] --> A[AccountingSnapshot]
  P[Prices synthétiques] --> S
  F[FX synthétique] --> S
  A --> S
  S --> R[Immutable ValuationResult]
  R --> H[Optionnel snapshot historique M05]
```

## Trois temps

- `valuation_as_of` : instant économique de la mesure ;
- `knowledge_cutoff` : dernière information admissible dans une valorisation `AS_KNOWN` ;
- `generated_at` : instant technique de génération.

Une observation future ou non démontrée disponible à la cutoff est rejetée. Une donnée inconnue reste `null` ou devient une `ValuationIssue`.

## Formule

Pour une valeur complète : `NAV = cash settled converti + market value des positions - passifs supportés`. Le cash réservé est inclus une seule fois dans le cash settled; `cash_available = cash settled - cash reserved` est un sous-total de liquidité, pas une seconde composante du NAV.

Le résultat peut être `COMPLETE`, `COMPLETE_WITH_WARNINGS`, `STALE`, `PARTIAL` ou `INVALID`. M05 ne produit pas de NAV after-tax définitive.
