# Consignes du projet ToutPrès

- Lire `docs/STATUS.md`, `docs/DECISIONS.md` et les documents produit concernés avant toute évolution.
- Garder les montants en FCFA sous forme d'entiers et calculer côté serveur commissions et frais.
- Ne jamais faire confiance au mobile pour les rôles, montants, statuts financiers ou confirmations de paiement.
- Ne jamais exposer la localisation précise d'un utilisateur à un autre utilisateur.
- Ne jamais appeler de vrai fournisseur SMS ou opérateur Mobile Money dans le développement ou les tests.
- Ne pas activer de séquestre réel sans revue juridique et intégration à un prestataire agréé.
- Interface utilisateur en français, accessible et utilisable sur Android d'entrée de gamme.
- Documenter toute nouvelle valeur par défaut dans `docs/DECISIONS.md`.
- Mettre à jour `docs/STATUS.md` à la fin de chaque phase ; ne pas déclarer une phase finie sans tests exécutés et réussis.
