# NAV et valeur nette d'actif

## Définitions

- **cash settled** : cash possédé et posté par M03 ;
- **cash reserved** : part réservée à une intention encore ouverte ;
- **cash available** : settled moins reserved ;
- **market value** : quantité détenue totale multipliée par un prix admissible et normalisé ;
- **receivables** : créances M03 explicitement dérivées du trial balance, hors cash disponible ;
- **gross assets** : cash settled plus market value plus receivables ;
- **liabilities** : passifs explicitement supportés par la projection comptable ;
- **NAV** : gross assets moins liabilities.

Une position réservée est toujours valorisée sur sa quantité détenue totale. Une intention pending ne retire pas de quantité et un achat pending n'en ajoute pas. Les commissions ou gains déjà postés ne sont pas déduits ou ajoutés une seconde fois.

Si une position obligatoire, une conversion FX ou l'intégrité M03 est inconnue, `NAV` est `null` et le résultat est partiel. Zéro n'est utilisé que pour un sous-total explicitement connu et vide.

```mermaid
flowchart TD
  C[Cash settled] --> G[Gross assets]
  MV[Market value] --> G
  G --> N[NAV]
  L[Passifs supportés] --> N
  C --> A[Cash available]
  RC[Cash reserved] --> A
```

Le rendement simple est publié seulement pour une NAV complète et un capital initial positif, sous forme exacte `(NAV - initial capital) / initial capital`.
