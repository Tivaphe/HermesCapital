# Réconciliation de valorisation

La réconciliation M05 commence par `LedgerService.replay` et `LedgerService.reconcile` sur une même révision. L'adaptateur `M03AccountingSnapshotAdapter` transforme ce résultat en objets immuables, sans appel d'écriture, y compris les créances M03 `1410/1420/1430` comme actifs distincts du cash. Une révision explicite est bornée par `upto_sequence` pour les journaux, mouvements, réservations et coûts.

Les contrôles couvrent l'équilibre des transactions, trial balance, cash non négatif, quantités non négatives, réservations bornées, coût de revient cohérent, révision capturée et frontière d'autorité. Un échec devient `ACCOUNTING_INTEGRITY_FAILURE` et bloque une NAV complète.

La persistance M05 est séparée : `0004_valuation` ajoute `valuation_snapshots` et `valuation_evidence`. Elle ne modifie pas les tables historiques et n'est pas une seconde comptabilité.
