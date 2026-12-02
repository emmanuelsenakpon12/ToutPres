# Backlog MVP et critères d'acceptation

## Authentification

- **US-01 Client — inscription par téléphone** : étant nouveau, je demande un code sur un numéro +229 valide. Le téléphone est normalisé ; le code expire, est haché en base, et les envois/essais sont limités.
- **US-02 Utilisateur — connexion** : un code valide à usage unique ouvre une session JWT ; un code expiré, incorrect ou déjà consommé est refusé.
- **US-03 Prestataire — profil et vérification** : le profil commence `pending`, puis seuls les modérateurs peuvent le vérifier ou le suspendre ; seuls les vérifiés sont recherchables.

## Marketplace

- **US-04 Client — catégories et recherche** : je filtre les prestataires par catégorie et rayon ; la réponse n'expose que la distance ou zone approximative.
- **US-05 Client — publier une demande** : la demande appartient à son auteur, exige une description valide et peut inclure une date et localisation privée.
- **US-06 Prestataire — répondre** : un prestataire vérifié répond avec un prix entier positif en FCFA ; le serveur applique le quota mensuel de quatre réponses gratuites.
- **US-07 Client — accepter** : seule une proposition liée à sa demande peut être acceptée ; une demande ne peut avoir qu'une proposition acceptée.
- **US-08 Parties — conversation** : seuls les participants lisent et écrivent dans la conversation de la demande.

## Paiement et réalisation

- **US-09 Client — paiement mock** : une tentative de paiement affiche son attente ; seul un webhook valide ou vérification serveur fait passer la commande à `paid_held`.
- **US-10 Système — grand livre équilibré** : chaque changement financier produit des écritures équilibrées, uniques, en XOF.
- **US-11 Parties — confirmer ou contester** : le client confirme l'achèvement ; le prestataire peut demander confirmation ; un litige avant libération bloque toute sortie.
- **US-12 Admin — résoudre un litige** : décision motivée de remboursement, libération ou partage, autorisée et auditée.
- **US-13 Système — auto-confirmation et reprise** : à échéance configurable de 72 h sans litige, confirmer automatiquement ; les tâches échouées sont visibles et rejouables.

## Confiance, vie privée, mobile

- **US-14 Parties — avis** : un avis par auteur et demande, seulement après libération.
- **US-15 Utilisateur — export/suppression** : demande d'export ou suppression de ses données ; conservation requise traitée selon avis juridique.
- **US-16 Utilisateur Android — réseau instable** : états de chargement, erreur, vide, réessai et statut serveur visible sans faux succès.

## Qualité obligatoire

Tester inscription, demandes, propositions, acceptation, permissions, webhook accepté/dupliqué/invalide, litige, remboursement/libération, échec et reprise de virement, auto-confirmation et avis.
