# Sécurité

## Modèle de sécurité

Hermes Capital traite des décisions financières fictives mais doit être conçu comme un système sensible. La priorité est d'empêcher qu'un agent, un contenu externe ou un défaut d'intégration transforme le simulateur en accès financier réel ou en système incontrôlable.

## Garanties obligatoires

- aucun compte de courtage réel ;
- aucun transfert de fonds ;
- aucun secret de trading ;
- aucune donnée financière personnelle ;
- aucune inférence cloud payante implicite ;
- aucune écriture agentique dans le code source, le ledger, les règles fiscales, les limites de risque ou les benchmarks privés ;
- tests par défaut hors ligne ;
- runtime séparé du code et des configurations de référence ;
- journaux sans conversations privées ni credentials ;
- aucun démarrage de l'expérience officielle pendant M03, M04, M05 ou M06 ;
- M04 et M05 restent strictement `PAPER`, offline et synthétiques, sans broker réel, settlement non supporté ou donnée live ;
- M06 reste limité aux observations externes, provenance et qualifications; il ne crée aucune mutation financière.

## Frontière comptable M03

Le domaine comptable pur n'importe ni infrastructure, ni CLI, ni réseau, ni LLM. Le service accepte des commandes internes normalisées et nommées ; il n'expose pas de méthode de posting générique, d'exécution SQL ou de choix de prix.

Chaque contexte doit fournir explicitement les identifiants d'expérience, fonds et compte. Le service ne choisit jamais implicitement le fonds officiel. Les opérations M03 sont synthétiques, internes, autorisées et en EUR comptable.

Les écritures postées sont append-only. Des triggers SQLite refusent les modifications/suppressions de l'historique. Une correction passe par une transaction compensatoire référencée, avec raison et autorisation. La réconciliation est en lecture seule et ne répare pas automatiquement une divergence.

Les clés d'idempotence, les hashes de payload et les références d'exécution sont persistés. Les transactions sont atomiques sous verrou SQLite ; les tests injectent des pannes pour vérifier l'absence d'effets partiels. Les backups et restaurations sont locaux, vérifiés par intégrité, et ne valent pas preuve de sauvegarde externe durable.

## Prompt injection et provenance

Les pages, flux RSS, documents et résultats de recherche sont des données non fiables. Leur contenu peut être analysé comme information mais ne peut jamais devenir une instruction système. Les actions sont déterminées par le code serveur, les autorisations et le mandat versionné.

## Permissions prévues

Avant d'activer un agent financier, l'OS devra séparer au minimum :

1. code source et dépendances ;
2. configurations immuables ;
3. runtime financier ;
4. évaluations privées de l'observateur ;
5. logs techniques.

Le profil Hermes n'est pas une frontière d'OS. Un plugin Python n'est pas une frontière d'OS. Les permissions doivent être appliquées au service et au système de fichiers.

## Données, archives et journaux

Ne pas journaliser des clés, tokens, contenus privés de navigateur, conversations non nécessaires ou raisonnements internes bruts. Les rapports de décision conservent les faits, sources, hypothèses, risques et résultats d'outils utiles à l'audit.

Toute archive portable M02/M03 doit exclure secrets, tokens, clés privées, `.env`, bases runtime, logs, caches, archives générées et fichiers personnels. Un manifeste et un checksum prouvent l'intégrité de l'archive produite, pas sa durabilité ni sa réception.

## Frontière broker M04

Le broker est interne et `PAPER`. Il ne choisit pas une autorité financière parallèle : les réservations, coûts, cash, positions et écritures passent par M03 dans la même transaction. Les observations sont synthétiques, versionnées, datées et soumises à la session, disponibilité, fraîcheur et provenance. Les données futures, live ou non supportées sont refusées ou signalées.

## Frontière valorisation M05

`ValuationService` ne reçoit que des snapshots et observations injectés. Il ne possède aucun accès SQLAlchemy ni méthode de posting. L'adaptateur M03 est read-only, la révision est capturée et une donnée future, un FX absent, un prix stale ou une disponibilité inconnue produit une issue explicite. `0004_valuation` ne persiste que des preuves dérivées insert-only; il ne peut pas modifier le ledger, les réservations, les positions, les coûts, les ordres ou les exécutions.

La liquidation M05 est strictement hypothétique. Elle ne soumet aucun ordre, ne consomme aucune liquidité, n'invente aucune taxe et n'utilise aucun provider réel. Les contrats JSON restent locaux et synthétiques.

## Frontière marché M06

M06/M06.1 traite les providers externes comme des données non fiables. Les réponses sont normalisées dans des objets immuables, bornées par HTTPS allowlisté, taille/timeout, retries, rate limit et circuit breaker, attachées à une provenance et refusées si elles sont futures, ambiguës, stale, incompatibles ou indisponibles à la cutoff. La qualité display/research/valuation/execution est séparée.

Le verrou global `HC_ENABLE_NETWORK_PROVIDERS=false` reste actif par défaut. Les adaptateurs publics n'utilisent ni credentials ni endpoints privés; un transport live doit être injecté et la variable globale explicitement activée. Les tests ordinaires ne font aucun appel réseau. `market.sqlite3` est séparée de `capital.sqlite3`, les révisions sont insert-only et le cache n'est pas une preuve de disponibilité historique.

M06 fournit seulement une qualification contrôlée à M04 et un adaptateur read-only à M05. Il ne poste pas de transaction, ne modifie pas un solde, une position, un ordre, une exécution ou un coût. Les corporate actions, splits/dividendes comptabilisés et trading réel restent interdits.

## Frontière API M08

L'API HTTP locale utilise des tokens bearer opaques dont seule l'empreinte SHA-256 est persistée. Les rôles et permissions sont recalculés côté serveur et chaque principal porte un scope explicite de fonds et de comptes ; une ressource hors scope est volontairement masquée par `404`. Les clés d'idempotence sont persistantes et liées au principal, au fonds, à l'opération et au hash du payload.

Le serveur n'accepte qu'un hôte loopback explicite, écoute par défaut sur `127.0.0.1:8766`, désactive CORS et documentation interactive, et refuse `reload`, wildcard et proxy headers. Liveness est minimal ; readiness est protégée. Les erreurs sont `application/problem+json`, portent un request ID et n'incluent ni token ni détail SQL. Les événements des routes `/api/v1` sont enregistrés dans l'audit structuré quand le schéma technique est disponible.

La migration `0006_api_security` est administrative et ne doit pas être exécutée implicitement par le serveur. La CLI `capital api principal` est le seul chemin de provisionnement prévu ; elle affiche un nouveau token une fois pour l'administrateur, sans le mettre dans les bases ou l'OpenAPI. Aucun endpoint de dépôt, retrait, reset comptable, injection de prix, SQL arbitraire, accès fichier ou trading réel n'existe.

## État de validation

Aucun service permanent, compte réel, credential, tâche planifiée, broker réel ou intégration externe n'a été créé. Le provider synthétique, la migration marché, le transport/parser public injecté, le cache, les contrôles temporalité/qualité, le chemin M06→M05, M07.1 synthétique et l'API M08 offline sont validés ou en cours de validation offline en Linux/WSL. Yahoo Finance, Kraken, BCE, Frankfurter et calendriers officiels restent `LIVE_NOT_VERIFIED`; Windows natif, PowerShell et permissions du poste du propriétaire restent `NOT_TESTED`. M08 n'active ni expérience officielle ni opération réelle.
