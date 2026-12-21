# Stratégie de test

## Objectifs

Les tests doivent distinguer une erreur d'agent d'une erreur de simulation. Les calculs financiers et la conservation de l'historique sont prioritaires sur l'interface. La suite par défaut reste hors ligne et ne lance jamais le fonds officiel.

## Pyramide

1. **Unit** : objets de valeur, comptes, journal, politiques, réservations et coût pur.
2. **Financial** : capital, cash, acquisitions/dispositions, weighted-average, crypto et FX.
3. **Integration** : Alembic, SQLite, persistance, backup/restauration et CLI diagnostique.
4. **Security** : frontière de service, contexte de fonds, autorisation, append-only et refus.
5. **Regression** : idempotence, rollback, reversal, replay déterministe et concurrence SQLite.
6. **Network** : séparés et opt-in ; aucun test réseau dans M03.

## Exigences M03

- fixtures synthétiques déterministes et identifiants explicites ;
- argent, coûts, frais et taux en `Decimal` ;
- aucune base runtime officielle ;
- horodatages explicites et horloge injectable ;
- équilibre débit/crédit par transaction et global ;
- idempotence persistante et conflit de payload ;
- rollback après injection de panne ;
- quantités/réservations non négatives et bornées ;
- weighted-average sans résidu de coût ;
- montants natifs, devise comptable EUR et références FX ;
- crypto synthétique sans réseau ;
- correction uniquement par compensation ;
- triggers d'immutabilité ;
- replay, trial balance et réconciliation read-only ;
- sauvegarde/restauration et intégrité SQLite ;
- concurrence writer SQLite ;
- test de sécurité contre cross-fund et posting générique ;
- aucune dépendance à un LLM ou à un réseau.

## Emplacements

```text
backend/tests/unit/accounting/
backend/tests/financial/accounting/
backend/tests/integration/accounting/
backend/tests/security/accounting/
backend/tests/regression/accounting/
fixtures/accounting/m03_synthetic_scenario.json
```

## Commandes

```text
uv run pytest
uv run pytest -q backend/tests/unit/accounting
uv run pytest -q backend/tests/financial/accounting
uv run pytest -q backend/tests/integration/accounting
uv run pytest -q backend/tests/security/accounting
uv run pytest -q backend/tests/regression/accounting
uv run ruff check .
uv run ruff format --check .
uv run mypy backend/src
```

## Rapport

Chaque rapport de jalon indique la commande, l'outil, le nombre de tests, les échecs et les éléments non exécutés. Un outil absent doit être signalé, pas contourné en silence. Une validation Linux ne devient pas une validation Windows par déduction.

## Historique observé

M02 a produit `136 passed`. Après ajout des tests M03, une exécution locale a produit `164 passed`, dont `28` tests M03 ciblés. Ces chiffres devront être recalculés et recopiés seulement après la séquence finale du rapport M03.
