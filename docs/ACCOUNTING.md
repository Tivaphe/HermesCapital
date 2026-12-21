# Comptabilité M03 — registre synthétique

## Statut et frontière

M03 fournit un registre financier **synthétique, local, hors ligne et en EUR** pour le développement du projet Hermes Capital. Il ne constitue pas un compte bancaire, un courtier, un moteur d'ordres, un fournisseur de prix, une valorisation complète, un moteur fiscal ou une expérience officielle.

Les opérations acceptées par le service sont des commandes internes normalisées : capital initial autorisé, réservation cash ou position, acquisition, disposition, conversion FX et reversal compensatoire. Une commande ne choisit ni prix de marché ni contrepartie et ne contacte aucun service externe.

Aucune commande générique « écrire une ligne » n'est exposée. Le futur agent ne reçoit pas une capacité directe d'écriture comptable.

## Autorités et séparation

1. Le domaine `hermes_capital.domain.accounting` contient les règles pures : comptes typés, lignes positives, équilibre, politiques, réservations et coût économique. Il n'importe ni SQLite, ni SQLAlchemy, ni CLI, ni Pydantic, ni réseau.
2. `LedgerService` valide le contexte synthétique explicite, l'autorisation, l'idempotence et les préconditions. Une opération complète utilise une transaction SQLite `BEGIN IMMEDIATE`.
3. Le repository et la migration Alembic persistent les événements, transactions, lignes et mouvements exacts.
4. `ProjectionService` reconstruit cash, quantités, réservations, coûts, résultats et trial balance depuis l'historique. Une projection n'est jamais une autorité mutable.
5. `ReconciliationService` ne corrige jamais l'historique automatiquement : il signale les écarts et propose une action corrective auditable.

## Devise et précision

- devise comptable obligatoire : `EUR` ;
- chaque transaction postée équilibre les débits et crédits en EUR ;
- les montants, quantités, coûts natifs et montants comptables sont calculés avec `Decimal` ;
- SQLite conserve les nombres financiers autoritaires dans des colonnes `TEXT` ;
- les montants natifs et la devise native restent attachés aux lignes qui en ont besoin ;
- une acquisition ou disposition non-EUR doit fournir explicitement son montant comptable EUR et sa référence d'observation FX ;
- les taux ne sont jamais déduits d'un float ou d'un prix implicite.

## Plan de comptes M03

Le plan déterministe est créé pour chaque fonds synthétique. Les comptes de présentation non postables servent de parents ; les comptes de mouvement sont postables.

| Code | Classe | Usage |
|---|---|---|
| `CASH_EUR`, `CASH_USD`, etc. | Actif | cash par devise native |
| `1200` | Actif | titres |
| `1300` | Actif | cryptoactifs synthétiques |
| `1400` | Actif | créances |
| `2100` | Passif | règlement payable |
| `3100` | Capitaux propres | capital initial unique |
| `3200` | Capitaux propres | résultat accumulé |
| `4100` | Produit | gains titres réalisés |
| `4400` | Produit | gains crypto réalisés |
| `4500` | Produit | gains FX réalisés |
| `5100` | Charge | commissions de trading |
| `5200` | Charge | commissions FX |
| `5300` | Charge | commissions crypto |
| `5500` | Charge | pertes titres réalisées |
| `5600` | Charge | pertes crypto réalisées |
| `5700` | Charge | pertes FX réalisées |

Les classes et le côté normal ne modifient pas la contrainte fondamentale : une transaction postée doit avoir au moins deux lignes positives et un total débit égal au total crédit.

## Mouvements et règles économiques

### Capital initial

Un contexte contient un montant EUR synthétique. Le posting `INITIAL_CAPITAL` est autorisé seulement avec une autorisation textuelle explicite et une égalité exacte avec le montant enregistré. Le fonds ne peut recevoir qu'une seule contribution initiale. Une nouvelle clé d'idempotence ne contourne pas cette règle.

### Acquisitions et dispositions

Une acquisition vérifie :

- quantité strictement positive ;
- prix multiplié par quantité égal à la considération brute dans la devise native ;
- commission non négative en EUR ;
- cash disponible, ou réservation cash compatible ;
- identifiant d'exécution non déjà comptabilisé.

Elle débite l'actif et la commission, puis crédite le cash et persiste une augmentation de quantité et de coût.

Une disposition vérifie la quantité disponible, le coût existant et la considération brute. Elle alloue le coût économique et comptabilise la différence en gain ou perte réalisé ; la commission reste une charge distincte. Le cash reçu net de commission est reconstruit par replay.

### Coût weighted-average

Chaque pool est identifié par compte, instrument et listing. Le coût est conservé en EUR. Une acquisition ajoute quantité et coût. Une disposition alloue :

```text
coût alloué = coût du pool × quantité disposée / quantité du pool
```

L'opération utilise le contexte Decimal local du domaine. La quantité et le coût sont vérifiés séparément pendant le replay ; une clôture remet explicitement le coût à zéro. Aucun résidu de coût ne doit subsister sur une position fermée.

### Crypto synthétique

Un instrument dont la classe commence par `CRYPTO` utilise les comptes crypto et leurs comptes de commissions/gains/pertes. Il reste une opération interne normalisée ; aucune clé, adresse, blockchain, fournisseur réseau ou cryptoactif réel n'est utilisé.

### FX

Une conversion accepte un `ExchangeRate` explicite, une paire différente, un montant cible qui doit égaler le taux, un montant de frais EUR et une référence d'observation. Le coût historique du cash source est obtenu depuis les mouvements de coût cash persistés. Une conversion source non-EUR vers EUR peut réaliser un gain ou une perte FX par rapport à ce coût ; les conversions intermédiaires conservent le coût comptable historique de la devise cible.

## Réservations

Les réservations ne changent pas le cash ou la quantité économique. Elles sont une suite d'événements append-only : création, consommation partielle/complète, libération ou expiration. Le disponible est calculé comme :

```text
cash disponible = cash économique - cash réservé
quantité disponible = quantité détenue - quantité réservée
```

Une réservation ne peut pas être créée au-delà du disponible, consommée deux fois ou utilisée par un autre compte/fonds. L'expiration exige une échéance explicite atteinte au temps métier fourni.

## Idempotence, atomicité et concurrence

L'idempotence est persistée par `(fund_id, operation_type, idempotency_key, payload_hash)`. Une répétition identique renvoie le résultat marqué `idempotent_replay=True`. Une réutilisation avec un payload différent est un conflit.

Chaque opération d'écriture est dans une transaction SQLite avec verrou d'écriture immédiat. Une injection de panne avant la fin doit annuler l'événement, les lignes, le mouvement, la révision et l'enregistrement d'idempotence. Les tests de concurrence utilisent uniquement des bases temporaires.

## Corrections et append-only

Les transactions et mouvements postés ne sont pas modifiés ni supprimés. Des triggers SQLite protègent les tables historiques. Une correction autorisée crée une transaction `REVERSAL` qui échange les côtés et ajoute les mouvements compensatoires. La politique M03 refuse les reversals dont l'historique possède des dépendances ultérieures ; le cas doit alors être traité par une nouvelle compensation documentée.

## Replay, trial balance et réconciliation

Le replay est bornable par `ledger_sequence`, ce qui permet de reconstruire un état historique. Le trial balance expose par compte les débits, crédits, solde de clôture et devise. La réconciliation contrôle au minimum : équilibre par transaction, équilibre global, replay, non-négativité cash/positions, coût et frontière autorité/projection.

Un échec de réconciliation bloque conceptuellement les nouveaux postings et demande l'examen d'une copie de la base. Aucun service de réconciliation ne réécrit la base pour « réparer » un écart.

## Sauvegarde locale et restauration

`backup_database` utilise l'API SQLite `backup` et vérifie `PRAGMA integrity_check`. `restore_database` applique la même opération dans le sens d'une restauration vers une nouvelle cible locale. Une archive ou une copie dans le workspace n'est pas une sauvegarde durable externe et ne prouve pas une réception par le propriétaire.

## Diagnostic et démonstration

Les commandes diagnostiques sont en lecture seule, sauf la démonstration qui crée une base temporaire supprimée à la fin :

```text
capital ledger status --json
capital ledger accounts --fund-id FUND-...
capital ledger history --fund-id FUND-...
capital ledger replay --fund-id FUND-...
capital ledger trial-balance --fund-id FUND-...
capital ledger reconcile --fund-id FUND-...
capital ledger backup --target D:\HermesCapital\runtime\backups\capital.sqlite3
capital ledger demo --json
```

`ledger demo` initialise uniquement un contexte synthétique isolé en mémoire disque temporaire. Il ne sélectionne jamais le fonds officiel et n'appelle pas de service externe.

## Limites connues de M03

M03 ne fournit pas lui-même de prix de marché, matching, API, dashboard, données réseau, fiscalité complète, stratégies, mémoire d'agent ou expérience officielle. M04 ajoute un broker PAPER séparé mais lui délègue toute autorité financière à ce ledger ; voir `docs/M04_BROKER.md`. Les scripts PowerShell et Windows natif restent `NOT_TESTED` dans le sandbox Linux. M04 est validé avec réserves sous `0.4.0-dev` ; aucune publication stable n'est autorisée.
