# M05 — Moteur de valorisation de portefeuille et NAV

## Autorisation et frontières

M05 est autorisé après `M04_COMPLETE_WITH_RESERVATIONS`. L'environnement observé est Linux/WSL dans `/home/user/HermesCapital`; Windows 11 natif reste différé et ne doit pas être déclaré testé. M06 n'est pas autorisé.

Le projet reste platform-independent, local, offline et synthétique. Aucun compte réel, fournisseur financier live, téléchargement de prix/FX, Hermes Agent, Strata, service système, expérience officielle, dépôt GitHub, authentification, push, commit automatique ou licence ne doit être créé. Les archives ne sont pas requises pour terminer M05.

Version cible après validation réelle : `0.5.0-dev` / `0.5.0.dev0`. Ne pas bump la version avant la validation finale.

## Objectif

Calculer une valeur économique déterministe, auditable et immutable d'un fonds fictif à une date explicite, à partir de :

- l'historique M03 comme seule autorité comptable ;
- une projection M03 cohérente et bornée à une révision ;
- les références M04 quand elles sont pertinentes ;
- les objets M02 `Money`, `Quantity`, `Price`, `ExchangeRate`, listings et instruments ;
- des prix/FX synthétiques admissibles ;
- une politique de valorisation versionnée ;
- un `valuation_as_of` et un `knowledge_cutoff` explicites.

La valorisation est read-only. Elle ne modifie jamais cash, quantités, réservations, coûts, gains réalisés, frais, écritures, ordres ou exécutions. Répéter la valorisation ne crée ni argent, ni mouvement, ni exécution, ni réservation.

## Revue obligatoire M04

Avant M05, vérifier les interfaces réelles et documenter dans `docs/CAPABILITY_MATRIX.md` :

- explication de la différence éventuelle entre le nombre de fichiers Ruff M03/M04 ;
- précision interne `Decimal`, précision comptable, précision de settlement et précision d'affichage ;
- capacités supportées et limitations pour EUR/FX/crypto, fractional holdings, listings, coûts, FX réalisé, réservations, reversals, replay, sessions, réconciliations et fills partiels.

Statuts de matrice : `SUPPORTED_AND_VERIFIED`, `SUPPORTED_WITH_LIMITATIONS`, `PARTIAL`, `NOT_IMPLEMENTED`, `DEFERRED`, `NOT_APPLICABLE`. Ne pas élargir M04 silencieusement.

## Architecture attendue

Domaine pur sans SQLAlchemy :

- `domain/valuation/` : politique, statuts, requête, résultat, sélection prix/FX, cash, positions, NAV, qualité, issues, allocation, liquidation ;
- `services/valuation/` : service read-only, adaptateur M03, sélection données, historique, réconciliation ;
- `infrastructure/database/valuation_models.py` et repository seulement si persistence requise ;
- tests unitaires, financiers, intégration et régression sous `backend/tests/.../valuation` ;
- fixtures synthétiques sous `fixtures/valuation/`.

Ne pas créer un second domaine portfolio incompatible, un ledger parallèle, un provider live, FastAPI, React ou une dépendance externe inutile.

## Concepts financiers obligatoires

Documenter séparément : capital initial, carrying value comptable, cash settled/native, cash réservé, cash disponible, market value, gross market assets, passifs enregistrés, NAV, résultat réalisé économique, résultat latent, résultat total, valeur de liquidation hypothétique et estimation post-fiscale. M05 ne calcule pas un NAV définitif après impôts et ne met pas en œuvre M11.

## Requête et snapshot

La requête typée doit au minimum porter : `request_id`, experiment/fund, `valuation_as_of`, `knowledge_cutoff`, `accounting_revision`, devise de base, versions/politiques prix et FX, scope/qualité, option liquidation, timezone de reporting et corrélation.

Le snapshot immutable doit conserver : identités, révisions M03/M04, timestamps, politiques/algorithme, statut/completude/qualité, cash/positions/receivables/passifs, gross assets, NAV, carrying value, cash total/disponible/réservé, market value securities/crypto, résultats réalisés/latents/total, commissions/taxes enregistrées, simple return, liquidation éventuelle, issues, références prix/FX et provenance.

Unknown reste `null` ou une issue explicite, jamais zéro.

## Intégration M03

Lire une révision cohérente dans une transaction read-only ou une projection vérifiée : contexte, capital, EUR, cash natif, réservations, quantités, coûts restants, gains/pertes/FX réalisés, revenus, commissions, coûts et passifs supportés, statut d'intégrité. Ne pas combiner plusieurs instants/révisions. Si la base change pendant la lecture, conserver la révision cohérente ou rejeter/retry selon une politique explicite.

M05 ne recalcule ni coût basis, ni frais historiques, ni événements d'acquisition/exécution aux prix courants.

## Cash et positions

Le cash EUR n'a pas besoin de FX. Un cash étranger exige un `ExchangeRate` admissible avec orientation explicite. Le cash réservé reste inclus dans la valeur totale ; seul le cash disponible est `settled - reserved`. Ne pas compter le cash réservé deux fois.

La valeur d'une position utilise la quantité détenue totale, pas seulement la quantité non réservée. Une vente pending ne retire pas la position ; un achat pending ne crée pas de position. Les positions fermées ont valeur courante et exposure nulles mais restent dans l'historique. Les positions négatives sont rejetées.

Le prix est normalisé par `QuoteUnit` avant multiplication. Conserver raw price, unité, coefficient, prix normalisé, devise native et observation.

## Prix, FX et temps

Sélection déterministe explicite : close officiel, last admissible, mid, bid conservateur ou référence selon policy. Aucun ask ne constitue une valeur de sortie garantie. Rejeter instrument/listing incompatible, quote future, ajustement inconnu et double conversion EUR listing.

Les taux M02 suivent la convention `EUR/USD = 1.10` : USD vers EUR = division. Conserver paire, direction, taux, nature, source, timestamps, observation et qualité. Les cross rates peuvent rester différés. Ne pas assimiler USDT/USDC à USD.

`valuation_as_of`, `knowledge_cutoff` et `generated_at` sont distincts. Une valorisation `AS_KNOWN` n'utilise que les observations disponibles à la cutoff ; une éventuelle reconstruction historique doit être séparée et étiquetée. Ne jamais utiliser une observation future.

La fraîcheur est configurable par catégorie : actions/ETF sessions, crypto continu, FX référence. Un marché fermé n'est pas automatiquement une erreur provider. Une donnée stale reste stale/indicative, jamais fraîche implicitement.

## Qualité et inconnues

Statuts possibles : `COMPLETE`, `COMPLETE_WITH_WARNINGS`, `PARTIAL`, `STALE`, `UNAVAILABLE`, `INVALID`. Issues structurées : prix/FX manquant, stale/future, quote unit non supportée, listing incompatible, suspendu/delisté, zero non vérifié, accounting integrity failure, coût manquant, asset/FX path non supporté, liquidation incomplète, révision incohérente, provenance insuffisante.

Une donnée absente n'est jamais convertie en zéro, parité ou perte. Une valorisation partielle retourne les sous-totaux connus et `NAV = null` si une donnée obligatoire manque ; elle ne retourne pas un faux rendement.

## Résultats, allocations et liquidation

NAV = gross market assets - passifs applicables supportés. Cash possédé et réservations ne doivent pas être double comptés ; realized gains et commissions déjà inclus dans le cash ne sont pas ajoutés/déduits une seconde fois.

Pour le fonds initial sans flux externe : `simple_return = (NAV - initial_capital) / initial_capital`, seulement si NAV complète, capital positif et accounting cohérent. Conserver ratio exact et affichage séparé.

Les résultats réalisés, latents, FX cash et dépenses sont séparés ; les écarts inexpliqués sont signalés, jamais absorbés dans `other gain`.

Les allocations par instrument, compte, classe, listing/native currency et métadonnées disponibles utilisent un dénominateur documenté. Les catégories UNKNOWN restent UNKNOWN ; aucun look-through ETF inventé. Les poids complets doivent se réconcilier selon la politique.

Une liquidation est optionnelle, read-only et hypothétique : bid/adverse slippage/commissions/FX explicites, sans soumettre, réserver, exécuter, consommer liquidité ou modifier M03/M04. Aucun impôt inventé.

## Persistence et migration

Si les snapshots historiques sont persistés, créer la migration suivante `0004_valuation` sans modifier `0003_broker`. Stocker les nombres financiers en texte `Decimal`, conserver les preuves minimales prix/FX, ne jamais écraser un snapshot historique, distinguer calcul temporaire/cache/snapshot historique, tester fermeture/réouverture et répétition.

## Scénarios de référence

Couvrir cash-only, achat immédiat, position gagnante/perdante, disposition partielle/complète, cash/position réservé, cash étranger et gain FX, sécurité étrangère, attribution locale/FX, EUR listing, GBX, crypto haute précision, stablecoin dépeg, prix/FX manquants, stale, weekend action vs crypto continu, future info, révision historique, cash zéro, perte importante, répétition et portefeuille multi-actifs.

Le portefeuille multi-actifs synthétique de référence doit produire, si toutes les données sont supportées :

- capital initial : `10000 EUR` ;
- cash : `2175 EUR` ;
- market value investie : `8330 EUR` ;
- NAV : `10505 EUR` ;
- coût économique : `7800 EUR` ;
- dépenses explicites : `25 EUR` ;
- unrealized gross : `530 EUR` ;
- résultat économique net : `505 EUR` ;
- simple return : `0.0505` / `5.05 %`.

Les valeurs restent synthétiques et ne sont pas des prix historiques réels.

## CLI, contrats et documentation

Ajouter, selon les conventions actuelles, `capital valuation demo`, `--json`, scénarios cash-only/profit/missing-data/multi-asset/fx-loss et `valuation reconcile`, toujours isolés, déterministes et français côté utilisateur. Ajouter des contrats JSON versionnés sous `docs/contracts/examples/` avec nombres financiers sous forme de chaînes et `null` distinct de zéro.

Créer/mettre à jour : `docs/PORTFOLIO_VALUATION.md`, `docs/NET_ASSET_VALUE.md`, `docs/VALUATION_POLICY.md`, `docs/PRICE_SELECTION.md`, `docs/FX_VALUATION.md`, `docs/VALUATION_QUALITY.md`, `docs/PORTFOLIO_ALLOCATION.md`, `docs/ECONOMIC_RESULTS.md`, `docs/LIQUIDATION_ESTIMATE.md`, `docs/HISTORICAL_VALUATION.md`, `docs/VALUATION_RECONCILIATION.md`, `docs/CAPABILITY_MATRIX.md`, `docs/progress/M05_PROGRESS.md`, `docs/reports/M05_REPORT.md`, ainsi que les documents globaux nécessaires. Inclure de courts diagrammes Mermaid et des ADR utiles sans duplication.

## Validation et arrêt

Lancer les contrôles réellement disponibles : tests complets et ciblés, Ruff, format, mypy, compileall, version, configuration, doctor, DB, demos, réconciliation, migration, close/reopen, historique et immutabilité. Ne pas désactiver de test ni inventer de résultat.

Décision finale obligatoire : `M05_COMPLETE`, `M05_COMPLETE_WITH_RESERVATIONS`, `M05_INCOMPLETE` ou `M05_BLOCKED`. Une NAV incorrecte, mutation comptable, donnée future ou substitution silencieuse d'une donnée manquante est critique. Après `docs/reports/M05_REPORT.md`, arrêter le travail. Ne pas démarrer M06.
