# Sélection des prix

Chaque prix porte un listing, une `QuoteUnit`, une date d'événement, une disponibilité et une provenance. Le montant brut est normalisé avant multiplication par la quantité. `GBX` est donc, par exemple, `250 GBX = 2.50 GBP` via un multiplicateur explicite; aucune déduction par convention n'est faite dans le service.

La sélection filtre le listing, rejette les événements postérieurs à `valuation_as_of`, exige une disponibilité démontrée à `knowledge_cutoff`, puis applique la priorité de la politique. À priorité égale, l'observation la plus récente est choisie avec un tie-break déterministe par disponibilité, référence et source.

Une observation stale reste marquée stale. Elle peut fournir une valeur indicative selon la politique, mais ne devient pas fraîche. Une quote unit incompatible, un listing inconnu, une observation sans disponibilité démontrée ou toutes les observations futures produisent une issue explicite.

Le prix sélectionné, son type, son unité, le montant normalisé et sa provenance sont conservés dans le résultat et peuvent être persistés comme preuve minimale.
