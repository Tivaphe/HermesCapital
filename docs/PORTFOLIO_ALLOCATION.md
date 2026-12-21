# Allocations et exposition préparatoire

M05 publie une allocation descriptive par cash, instrument/listing et classe d'exposition connue. Le dénominateur est capturé dans la politique (`NAV` par défaut, sinon `GROSS_ASSETS`). Les poids inconnus restent `null`; aucune allocation look-through d'un ETF n'est inventée.

Une allocation complète signifie que le dénominateur et tous les composants de la scope sont connus. Des passifs peuvent faire que les poids d'actifs rapportés sur NAV ne somment pas exactement à 100 %; le dénominateur et ce comportement sont affichés, pas masqués.

Les métadonnées absentes restent `UNKNOWN`. L'exposition préparatoire n'est ni un moteur de risque, ni un calcul de levier, ni une attribution fiscale.

```mermaid
flowchart LR
  A[Valeurs base currency] --> G[Groupement déterministe]
  D[Dénominateur policy] --> W[Poids ou null]
  G --> W
  W --> O[AllocationResult]
```
