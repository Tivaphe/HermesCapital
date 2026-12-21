# ADR-013 — Frontière du registre comptable M03

- **Statut :** accepté pour M03
- **Date :** 2026-12-20

## Contexte

Le domaine M02 contient des objets financiers mais aucune autorité persistante pour un grand livre. M03 doit permettre une comptabilité synthétique auditable sans donner à un agent une écriture SQL ou journal générique.

## Décision

Le domaine comptable pur expose uniquement des invariants et des types. `LedgerService` expose des opérations internes normalisées : capital initial autorisé, réservations, acquisitions, dispositions, conversions FX et reversals. Les prix, ordres, brokers, données réseau et services externes sont absents de cette frontière.

Le contexte doit porter explicitement les identifiants d'expérience, de fonds et de compte. Aucun fonds officiel n'est sélectionné implicitement.

## Conséquences

Le service est plus verbeux mais son autorisation est inspectable. Toute nouvelle opération comptable devra être une commande nommée, validée, idempotente et documentée ; une interface d'écriture arbitraire est interdite.
