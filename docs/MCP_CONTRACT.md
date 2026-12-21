# Contrat MCP financier

## Statut

Le serveur MCP n'est pas connecté au jalon M00. Ce document décrit les capacités souhaitées pour M14 avec MCP Streamable HTTP.

## Règle de conception

MCP expose des outils contrôlés ; il n'expose pas la base brute ni une permission de modifier l'état sans validation métier. Le serveur reste une façade vers les services applicatifs.

## Outils cibles

```text
get_fund_state
get_portfolio
get_positions
get_recent_events
get_market_observation
search_research
record_decision_report
submit_paper_order
get_order_status
request_valuation
```

Les noms et schémas exacts seront versionnés avant intégration Hermes.

## Outils de lecture

Les lectures doivent indiquer l'instant de calcul, la fraîcheur et la provenance des données. Un état absent ou périmé doit être signalé comme tel.

## Outils de commande

`submit_paper_order` accepte une intention d'ordre mais le serveur calcule les coûts, vérifie le mandat, vérifie le prix admissible, applique les contraintes et décide de l'exécution. Le prix transmis par le LLM n'est jamais autoritaire.

Chaque commande exige une clé d'idempotence et renvoie un résultat explicite : accepté, refusé, exécuté, en attente ou erreur.

## Sécurité et transport

Le transport est local par défaut. L'authentification, l'autorisation, la liste des outils exposés et les limites de taille doivent être définies avant toute connexion à Hermes. Aucun MCP externe n'est configuré dans M00.

## Audit

Chaque appel utile à la décision conserve outil, paramètres normalisés, résultat résumé, timestamps et identifiant de session. Les secrets et les raisonnements internes bruts ne sont pas enregistrés.
