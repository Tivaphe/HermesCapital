# ADR-012 — Provenance et disponibilité temporelle

- **Statut :** accepté pour M02
- **Date :** 2026-12-20

## Contexte

Une information peut concerner un événement antérieur mais n'avoir été publiée qu'après une décision. Utiliser son timestamp de marché seul créerait un look-ahead bias.

## Décision

Les observations conservent au minimum observation, disponibilité éventuelle, source, qualité et validité. Une disponibilité inconnue reste `None`. `Provenance.is_admissible_at` renvoie true, false ou unknown sans inventer de date.

## Alternatives

- utiliser uniquement `observed_at` : rejeté ;
- remplacer disponibilité inconnue par observation : rejeté ;
- remplacer une valeur manquante par zéro : rejeté.

## Conséquences

Les futurs fournisseurs doivent mapper leurs timestamps et signaler leurs limites. Les moteurs de décision pourront exclure les informations apparues après la décision.
