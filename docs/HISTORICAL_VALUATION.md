# Valorisation historique et as-known

Une requête conserve trois timestamps : `valuation_as_of`, `knowledge_cutoff`, `generated_at`. En mode `AS_KNOWN`, un prix ou un FX doit avoir été observé au plus tard à `valuation_as_of` et être démontré disponible à la `knowledge_cutoff`. Une observation future fournie dans une fixture est rejetée.

Le mode `HISTORICAL_RECONSTRUCTION` est une étiquette distincte; il ne donne pas le droit de remplacer une disponibilité inconnue ni d'utiliser des données futures. M05 ne fabrique pas de calendrier réel et ne télécharge pas d'historique live.

Une révision M03 explicite borne le replay à une séquence. Le snapshot garde cette révision, les politiques et les références de faits. Les snapshots persistés sont insert-only et ne sont pas écrasés par un recalcul ultérieur.
