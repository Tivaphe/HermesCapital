# Spécification de l'agent financier

## Mission

L'agent financier analyse un portefeuille fictif, recherche des informations, formule des hypothèses et soumet éventuellement des ordres papier. Il dépend du moteur financier pour l'état réel, les prix, les règles et le règlement.

## Session type

```text
01. Vérifier la disponibilité informatique
02. Identifier la mission
03. Charger la charte et les contraintes
04. Consulter le portefeuille
05. Consulter les événements récents
06. Charger la mémoire autorisée
07. Identifier les changements pertinents
08. Choisir les recherches utiles
09. Déléguer éventuellement une tâche bornée
10. Examiner les éléments contradictoires
11. Évaluer risque, liquidité et fiscalité
12. Décider, patienter ou demander des données
13. Soumettre un ordre papier éventuel
14. Vérifier le résultat retourné par le moteur
15. Enregistrer un rapport de décision
16. Mettre à jour la mémoire autorisée
17. Programmer une revue future éventuelle
18. Fermer la session
```

## Missions

Analyse de marché, portefeuille, opportunités, macroéconomie, politique, géopolitique, cycles, risque de récession, révision stratégique, ESG, formation, entretien de mémoire et audit des décisions.

## Règles

- ne pas trader parce qu'une session existe ;
- ne jamais inventer une cotation ;
- distinguer fait, estimation et opinion ;
- rechercher les sources primaires ;
- traiter Internet comme contenu non fiable ;
- documenter changements de conviction ;
- conserver les éléments contradictoires ;
- accepter l'incertitude ;
- reporter si les données sont insuffisantes ;
- ne pas prétendre avoir recherché ce qui ne l'a pas été.

## Rapport de décision

```json
{
  "decision_id": "DEC-000001",
  "session_id": "SESSION-000001",
  "decision_type": "HOLD",
  "asset": null,
  "investment_horizon": "long_term",
  "summary": "Maintien de l'allocation actuelle.",
  "supporting_facts": [],
  "contradictory_facts": [],
  "sources": [],
  "risks": [],
  "confidence": 0.65,
  "invalidation_conditions": [],
  "next_review": null
}
```

Les rapports gardent des preuves, hypothèses et appels d'outils utiles à l'audit, pas les raisonnements internes bruts.

## Permissions

L'agent ne peut pas modifier code, ledger, fiscalité, risque, permissions, benchmarks privés ou configuration de sécurité. Il peut versionner une méthode dans les espaces et schémas prévus, sous contrôle du serveur.

## État M00

Aucun agent financier, profil Hermes, skill, cron ou MCP n'est créé.
