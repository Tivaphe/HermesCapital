# Design du dashboard

## Direction artistique

Le dashboard doit être professionnel, dense mais lisible, et ne pas ressembler à un assemblage de cartes génériques. Mode sombre par défaut, navigation latérale rétractable, états de chargement et erreurs explicites.

## Palette de référence

```css
:root {
  --hc-background: #080d14;
  --hc-surface: #101722;
  --hc-surface-raised: #151e2d;
  --hc-border: #222e40;
  --hc-primary: #36e0b4;
  --hc-ai: #a78bfa;
  --hc-positive: #34d399;
  --hc-negative: #fb7185;
  --hc-warning: #fbbf24;
  --hc-text: #f1f5f9;
  --hc-muted: #8494ab;
}
```

## Interface

- français pour les libellés ;
- Inter ou Geist pour le texte ;
- JetBrains Mono pour les données techniques ;
- chiffres tabulaires ;
- formats français pour dates et montants ;
- indicateur de fraîcheur des cotations ;
- distinction visuelle entre démonstration et portefeuille officiel ;
- densité d'information réglable ;
- responsive sans cacher les erreurs.

## Pages prioritaires

| Page | Priorité |
|---|---:|
| Vue d'ensemble | P0 |
| Portefeuille | P0 |
| Transactions | P0 |
| Allocation | P0 |
| Historique de performance | P0 |
| Configuration du fonds | P0 |
| Santé des services | P0 |
| Centre de contrôle IA | P1 |
| Journal de gestion | P1 |
| Risque et hedging | P1 |
| Fiscalité | P1 |
| Benchmarks | P1 |
| Watchlist | P1 |
| Intelligence économique | P2 |
| Mémoire | P2 |
| Learning Lab | P2 |
| Strategy Lab | P2 |
| Dialogue avec le gestionnaire | P3 |

## Règles de présentation

Les chiffres calculés par le backend doivent être identifiés par une source et un instant. Le navigateur ne doit pas recalculer seul une performance officielle. Une cotation périmée, une absence de donnée ou un portefeuille de démonstration doivent être explicitement signalés.

## État M09

L'autorisation M09 a été donnée le 21 décembre 2026. Le tableau de bord initial React/TypeScript est en cours : les pages P0 sont présentes en lecture seule, avec mode synthétique clairement marqué et raccordement optionnel à l'API M08. Les pages P1–P3 restent hors périmètre. Voir `docs/milestones/M09-frontend-initial.md`.
