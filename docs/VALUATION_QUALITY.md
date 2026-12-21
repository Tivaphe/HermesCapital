# Qualité, fraîcheur et inconnues

Les issues M05 sont structurées avec code, catégorie, message, référence et indication d'impact NAV. Les catégories distinguent au minimum comptabilité, actions, ETF, crypto, FX et métadonnées.

Les statuts globaux sont `COMPLETE`, `COMPLETE_WITH_WARNINGS`, `STALE`, `PARTIAL`, `UNAVAILABLE` et `INVALID`. Un prix stale peut donner `STALE` avec NAV indicative; une donnée indispensable absente donne `PARTIAL` et `NAV = null`. Une incohérence M03 donne `INVALID`.

`AS_KNOWN` exige que la disponibilité soit connue et antérieure à la cutoff. `available_at = null` n'est pas assimilé à disponible. Une valeur manquante, une devise absente ou une qualité inconnue n'est jamais remplacée par zéro.

Les seuils de fraîcheur sont par catégorie : ils ne déduisent pas les horaires réels d'un marché et ne transforment pas un week-end en erreur provider. Les scénarios synthétiques couvrent stale, futur, absence, crypto continue et action hors séance.
