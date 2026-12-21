# Phase I Financial Core — capacités de sortie

**Date :** 2026-12-20  
**Version :** `0.7.1-dev` / `0.7.1.dev0`  
**Décision :** `ACCEPTED_WITH_RESERVATIONS`  
**Périmètre :** local, synthétique, offline-first, PAPER

Cette matrice décrit ce qui est réellement démontré à la sortie de Phase I. `SUPPORTED_WITH_LIMITATIONS` ne signifie ni production, ni accès live, ni autorisation M08.

| Capacité | Statut | Preuve / limite explicite |
|---|---|---|
| M03 journal double entrée, replay, réconciliation | `SUPPORTED_AND_VERIFIED` | suite M03 et scénario Phase I ; M03 reste l'autorité |
| Capital initial sans apport externe | `SUPPORTED_AND_VERIFIED` | une seule écriture `INITIAL_CAPITAL`, scénario `10000 EUR` |
| Cash EUR settled/reserved/available | `SUPPORTED_AND_VERIFIED` | réservations M04 et contrôles cash |
| Positions, coût weighted-average, vente partielle | `SUPPORTED_AND_VERIFIED` | scénario `10 → 20 → 15`, coût final `750 EUR` |
| Ratios rationnels de transformation | `SUPPORTED_WITH_LIMITATIONS` | numérateur/dénominateur dans transformation M07 ; objets financiers `Decimal` |
| FX explicite direct / inverse | `SUPPORTED_WITH_LIMITATIONS` | preuves FX synthétiques ; cross-rates non documentés restent refusés |
| Retenue inconnue | `SUPPORTED_AND_VERIFIED` | reste en revue, jamais convertie en zéro |
| M04 broker PAPER | `SUPPORTED_WITH_LIMITATIONS` | ordres/fills/réservations offline ; aucune contrepartie réelle |
| Ordres M04 ouverts autour d'un split | `SUPPORTED_WITH_LIMITATIONS` | réservation conservée et limite vérifiée ; ajustement automatique générique des ordres n'est pas promis |
| M07 dividendes/distributions EUR | `SUPPORTED_WITH_LIMITATIONS` | termes synthétiques vérifiés ; aucune règle fiscale implicite |
| Créance income M03 → M05 | `SUPPORTED_AND_VERIFIED` | comptes `1410/1420/1430` exposés comme receivables, hors cash disponible |
| Paiement d'une créance | `SUPPORTED_AND_VERIFIED` | paiement via commande M03, idempotence, NAV avant/après stable |
| Corporate actions USD / paiement FX | `SUPPORTED_WITH_LIMITATIONS` | `FxEvidence` obligatoire ; pas de conversion bancaire implicite |
| Split `2:1` | `SUPPORTED_AND_VERIFIED` | quantité doublée, prix synthétique divisé, coût total conservé |
| Reverse split `1:3` / CIL | `SUPPORTED_WITH_LIMITATIONS` | `10 × 1/3`, prix CIL explicite ; autres politiques de fraction restent en revue |
| Actions complexes / merger / crypto | `DETECTION_REVIEW` | aucune comptabilisation automatique |
| M05 valorisation read-only | `SUPPORTED_AND_VERIFIED` | aucun journal M03/M04 ajouté par M05 |
| M05 NAV complète | `SUPPORTED_WITH_LIMITATIONS` | prix/FX admissibles requis ; inconnue ⇒ NAV nulle/partielle |
| M06 sélection temporelle | `SUPPORTED_WITH_LIMITATIONS` | offline et fixtures ; providers live non vérifiés |
| Causalité broker | `SUPPORTED_AND_VERIFIED` | future, closed, stale, terminal et identité testés |
| Calendrier XNYS/XNAS | `SUPPORTED_WITH_LIMITATIONS` | `exchange_calendars` local épinglé ; pas d'attestation officielle |
| Yahoo raw close / adjustment | `SUPPORTED_WITH_LIMITATIONS` | parseur et fixtures ; endpoint public non contractuel, live non vérifié |
| Calendrier FX | `SUPPORTED_WITH_LIMITATIONS` | calendrier inconnu explicitement conservateur ; aucune date bancaire inventée |
| Contrats JSON M04–M07 | `SUPPORTED_AND_VERIFIED` | JSON Schema Draft 2020-12, fixtures positives/négatives et CLI M07 |
| CLI diagnostics / demo | `SUPPORTED_WITH_LIMITATIONS` | démonstrations isolées et offline ; pas de service permanent |
| Deux bases SQLite séparées | `SUPPORTED_AND_VERIFIED` | `capital.sqlite3` + `market.sqlite3`, migrations et redémarrage |
| Migration head | `SUPPORTED_AND_VERIFIED` | capital `0005_corporate_actions`, market `market_0001_initial` |
| Restart / idempotence | `SUPPORTED_AND_VERIFIED` | paiement, split, fill et snapshot rejoués sans doublon |
| Providers live / licences / termes officiels | `NOT_VERIFIED` | hors acceptance offline |
| Windows natif / PowerShell | `NOT_TESTED` | sandbox Linux/WSL seulement |
| API locale / frontend | `DEFERRED` | M08/M09 interdits |
| Expérience officielle | `NOT_STARTED` | explicitement interdite pour cette demande |
| Trading réel | `DISABLED` | aucun compte ni broker réel |

## Verdict de capacité

Phase I est exploitable comme socle financier **synthétique/offline/PAPER**, avec preuves de séparation des autorités, de réconciliation et de conservation historique. Elle n'est pas une autorisation de service live, d'expérience officielle, d'API ou de trading réel.

```text
M08 AUTHORIZED: NO
M08 STARTED: NO
OFFICIAL EXPERIENCE: NOT_STARTED
REAL TRADING: DISABLED
```
