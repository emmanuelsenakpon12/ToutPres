# Performance — budgets et mesures

> Ce document a été créé lors de la finalisation du MVP : le brief le référençait, mais il n'existait pas dans le dépôt. Les budgets viennent du brief et restent à valider sur de vrais téléphones.

## Budgets

| Indicateur | Budget | Mesure actuelle |
|---|---|---|
| Téléchargement de l'application (APK/AAB) | inférieur à 25 Mo | Non mesuré : aucun build Android de préproduction. |
| JavaScript minifié | inférieur à 3 Mo | Non mesuré sur build natif. Le build web (`expo export --platform web`) est exécuté en CI ; sa taille doit être relevée à chaque build. |
| Premier écran | moins de 4 s sur Android 8, 2 Go de RAM, 3G simulée | Non mesuré : aucun appareil de test disponible. |
| Données du premier écran | moins de 150 Ko | Non mesuré. Les catégories et la première page de prestataires (20 éléments) sont les seules données chargées. |

## Règles appliquées dans le code

- Pas de bibliothèque entière importée ; icônes importées une à une (`lucide-react-native`).
- Listes paginées par 20 côté API.
- Réponses API limitées aux champs utilisés (sérialiseurs dédiés).
- Aucun chargement automatique de vidéo ; images en WebP à trois tailles : **à faire** (aucune image de production n'est encore disponible).
- Photos redimensionnées à 1280 px et compressées avant envoi : **à faire** (envoi de photos non livré).
- Compression gzip : à vérifier au niveau du reverse proxy, non configuré dans ce livrable.

## Gate CI

La fusion doit être bloquée si un budget est dépassé. Le contrôle automatique n'est pas encore branché : il dépend d'un build Android de préproduction et d'une mesure de taille des bundles. Tant qu'il n'est pas en place, les budgets sont contrôlés manuellement avant chaque passage en préproduction.

## Procédure de mesure sur appareil d'entrée de gamme

1. Installer le build `preview` sur un Android 8 avec 2 Go de RAM.
2. Activer une limitation réseau 3G simulée (outils développeur ou application dédiée).
3. Mesurer le temps jusqu'à l'affichage du premier écran (chronomètre au lancement, arrêt à l'affichage de « De quel service avez-vous besoin ? »).
4. Relever la taille de l'APK/AAB et du bundle JavaScript, et le volume de données téléchargées au premier écran.
5. Consigner les résultats dans `docs/STATUS.md`.
