# Valorisation FX

La convention est explicite : `EUR/USD = 1.10` signifie qu'un EUR vaut 1.10 USD. Pour convertir USD vers EUR, M05 divise par 1.10. Une observation inverse est utilisée seulement par inversion mathématique conservant la paire et la provenance d'origine.

Les chemins directs et inverses sont supportés. Les cross rates et les conversions implicites par devise de référence sont différés. La devise identique est une identité arithmétique, pas une observation de parité. USDT et USDC ne sont pas USD sans observation propre.

Un cash étranger ou un prix dans une devise étrangère sans FX admissible rend le sous-total concerné inconnu et bloque une NAV complète. Les timestamps de marché, de disponibilité, la direction, la qualité et la référence sont conservés.

```mermaid
flowchart LR
  N[Valeur native] --> D{Paire directe ?}
  D -- oui --> C[Conversion explicite]
  D -- non --> I{Paire inverse ?}
  I -- oui --> C
  I -- non --> U[FX_MISSING / NAV partielle]
```
