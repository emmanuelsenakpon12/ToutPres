# Bibliothèque de composants

## Principes d'implémentation

- Toutes les couleurs, tailles, espacements et rayons proviennent de `tokens.json` et de leur export TypeScript ; pas de valeurs visuelles arbitraires dans les écrans.
- Contraste WCAG AA, textes français explicites et zones tactiles d'au moins 44 px.
- États disabled, chargement, erreur et focus visibles.
- Icônes Lucide ; aucune emoji dans l'interface.
- Photos absentes : utiliser un placeholder neutre, jamais d'image générée.

## Composants

| Composant | Usage / états |
|---|---|
| Button | Variantes primaire, secondaire et danger ; libellé accessible, état occupé et désactivé. |
| TextField | Label persistant, erreur associée, clavier adapté, saisie téléphone normalisée. |
| ProviderCard | Nom, catégorie, distance approximative, statut de vérification, note et placeholder avatar. |
| RequestCard | Catégorie, résumé, zone approximative, statut et nombre de propositions. |
| StatusBadge | Libellé en français et couleur d'état accompagnée de texte, jamais la couleur seule. |
| OrderCard | Parties, montant FCFA, statut de paiement toujours visible, prochaine action. |
| ReviewCard | Note accessible, auteur et texte ; avis uniquement après libération. |
| BottomNavigation | Accueil, demandes, messages, profil ; indication textuelle du tab actif. |

## États de page

Chaque liste et formulaire distingue chargement, erreur réessayable, absence de résultat et contenu. Les erreurs réseau gardent les brouillons pertinents et n'indiquent jamais une opération financière réussie sans confirmation du serveur.
