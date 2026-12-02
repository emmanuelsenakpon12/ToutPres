# Périmètre MVP

## Inclus

- Inscription et connexion par téléphone +229 via code à usage unique.
- Profil client ou prestataire ; validation manuelle des prestataires dans Django admin.
- Catégories, recherche de prestataires vérifiés et demandes géolocalisées.
- Propositions tarifées, acceptation unique, conversation par demande.
- Commande et flux financier modélisés avec adaptateurs de paiement fictifs.
- Grand livre équilibré, suivi du statut de paiement, confirmation, litige et résolution auditée.
- Avis postérieurs à la libération ; quotas de propositions configurables.
- Notifications in-app ; adaptateurs SMS et push.
- Export et suppression sur demande, modération et signalements.
- Application mobile Android en français avec états chargement/vide/erreur.

## Explicitement exclus du lancement réel

- Appels à des opérateurs Mobile Money ou fournisseurs SMS réels.
- Détention de fonds au nom de tiers avant validation juridique et partenaire habilité.
- Déploiement en production ou publication sur un store.
- Garanties de vérification d'identité avancées sans fournisseur / processus validé.
- Tarification d'abonnements non approuvée ; placeholders configurables uniquement.

## Rôles

- Client : publie une demande, choisit une proposition, paie, confirme, évalue ou signale.
- Prestataire : complète son profil, soumet des justificatifs, reçoit des demandes, propose un prix, échange et demande confirmation.
- Modérateur : vérifie, suspend, traite les signalements et litiges selon une décision motivée.
- Administrateur financier : opérations de remboursement/libération séparées, journalisées et idempotentes.

## Critères de sortie

- Tests de permissions et de flux de bout en bout verts.
- Aucun statut financier modifiable par le client mobile.
- Grand livre et solde vérifiables par invariant.
- Parcours utilisables sur Android d'entrée de gamme et erreurs réseau explicites.
- Avis juridique et contrats opérateurs requis avant activation financière réelle.
