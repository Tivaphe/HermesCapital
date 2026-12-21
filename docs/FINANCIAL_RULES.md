# Règles financières et invariants

## 1. Autorité comptable

Le registre M03 et son replay sont les autorités pour les écritures, cash, quantités, réservations et coûts synthétiques. Un modèle IA peut fournir une intention hors de cette frontière ; il ne peut jamais fournir une écriture ou un montant calculé.

Les opérations M03 sont internes, normalisées, autorisées et explicitement rattachées à une expérience, un fonds et un compte. Aucun fonds officiel n'est sélectionné implicitement.

## 2. Écritures équilibrées

Chaque transaction postée possède au moins deux lignes positives, une devise comptable EUR, un événement source et un total débit égal au total crédit. Exemple pour le capital initial :

```text
Débit  CASH_EUR                 10 000,00
Crédit Initial capital          10 000,00
```

Exemple d'acquisition synthétique de titres pour 1 000 EUR avec 2 EUR de commission :

```text
Débit  Actif titres              1 000,00
Débit  Commission                   2,00
Crédit CASH_EUR                   1 002,00
```

Les commissions sont des charges distinctes ; elles ne sont pas soustraites une seconde fois du coût économique de l'actif.

## 3. Invariants M03

- toute opération d'écriture est atomique ;
- débits et crédits sont équilibrés par transaction et globalement ;
- l'argent comptable est en EUR et les montants sont exacts en `Decimal` ;
- les montants natifs, quantités, références historiques et observations FX sont conservés ;
- une clé d'idempotence répétée avec le même payload ne double pas l'exécution ;
- une clé réutilisée avec un autre payload est rejetée ;
- un identifiant d'exécution ne peut pas être comptabilisé deux fois ;
- le capital initial est unique, positif, explicitement autorisé et égal au contexte ;
- les cash et positions ne deviennent pas négatifs dans le replay ;
- une réservation reste bornée par le disponible et suit une machine d'état append-only ;
- une acquisition vérifie prix × quantité = considération brute ;
- une disposition exige une quantité et un coût économique existants ;
- le coût weighted-average n'a pas de résidu sur une position fermée ;
- une conversion FX exige un taux, une paire, une cible cohérente et une référence explicite ;
- les écritures postées et mouvements ne sont ni modifiés ni supprimés ;
- une correction est une compensation/reversal avec raison, autorisation et référence ;
- une projection ne remplace jamais l'historique autoritaire ;
- une donnée manquante n'est pas un zéro inventé ;
- les timestamps sont timezone-aware et stockés canoniquement en UTC.

## 4. Coût économique

Pour un pool instrument/listing homogène :

```text
coût alloué = coût du pool × quantité disposée / quantité du pool
```

Les quantités de coût et de détention sont suivies séparément pendant le replay. Quand la quantité est nulle, le coût doit être exactement nul. Les frais de trading et les gains/pertes réalisés ont des comptes distincts.

## 5. Réservations

```text
cash disponible = cash économique - cash réservé
quantité disponible = quantité détenue - quantité réservée
```

Une réservation ne modifie pas le cash ou la position économique. Ses événements sont création, consommation, libération ou expiration. Une expiration exige une échéance explicite atteinte au temps métier fourni.

## 6. Crypto synthétique et FX

Les classes `CRYPTO` utilisent les comptes crypto, sans wallet, clé, chaîne, réseau ou fournisseur. Une conversion FX utilise un `ExchangeRate` explicite. Le coût historique de la devise source provient des mouvements cash persistés ; un écart vers une cible EUR est un gain/perte FX réalisé.

## 7. Valorisation hors M03

La valorisation de marché complète, les prix, la fraîcheur et les métriques de performance non réalisées restent hors M03 et ne doivent pas être simulés par le registre. Une future valorisation devra exposer ses observations, timestamps et provenance.

## 8. Chronologie

Une opération peut distinguer :

```text
decision_at
market_event_at
market_data_available_at
executed_at
effective_at
recorded_at
```

M03 conserve `effective_at` et `recorded_at` et réutilise la clock injectable. Les taux du domaine M02 conservent leur disponibilité ; aucun look-ahead n'est ajouté par le ledger.

## 9. Rounding et stockage

M02 définit une précision `Decimal` locale et des politiques d'arrondi explicites (`HALF_EVEN`, `HALF_UP`, `DOWN`). M03 stocke les montants autoritaires dans des colonnes SQLite `TEXT` et n'utilise pas `REAL` pour les calculs financiers. Les conversions de stockage sont contrôlées et testées en round-trip.

## 10. Périmètre et sécurité

Les règles de ce document couvrent le domaine financier M02/M03 ; le broker M04 est séparé dans `docs/M04_BROKER.md` et ne peut jamais devenir l'autorité comptable. Restent hors périmètre : broker réel, prix réel, fournisseur réseau, valorisation complète M05, fiscalité complète M11, API, dashboard, MCP, Hermes, Strata, mémoire agent, stratégie, benchmark ou expérience officielle.

Le détail opérationnel est dans [`docs/ACCOUNTING.md`](ACCOUNTING.md). Les décisions d'architecture sont dans ADR-013 à ADR-016.
