# Estimation de liquidation hypothétique

L'option de liquidation est désactivée par défaut. Quand elle est activée, M05 applique à une valeur connue des hypothèses explicites de bid/adverse slippage, commission et spread FX. Le résultat est une estimation théorique en devise de base, pas une promesse de prix, pas une transaction et pas une NAV after-tax.

Aucune réservation, soumission, exécution, consommation de liquidité ou écriture M03/M04 n'est déclenchée. Les valeurs manquantes rendent l'estimation incomplète avec `LIQUIDATION_INCOMPLETE`.

```mermaid
flowchart LR
  MV[Market value connue] --> B[Hypothèses bid/slippage]
  B --> F[Frais hypothétiques]
  F --> N[Net proceeds indicatif]
  N -. ne touche pas .-> L[M03 ledger]
```
