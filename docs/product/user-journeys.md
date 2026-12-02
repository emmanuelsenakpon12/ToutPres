# Parcours utilisateurs

## Client

1. S'inscrit avec son numéro béninois ; reçoit un code à usage unique.
2. Cherche un service par catégorie, mot-clé et zone approximative.
3. Publie une demande avec description, catégorie, lieu approximatif et échéance souhaitée.
4. Compare les propositions et le statut vérifié, puis en accepte une seule.
5. Échange dans la conversation rattachée à la demande.
6. Reçoit un lien de paiement ; paie dans l'environnement du prestataire externe. Le statut n'est confirmé que par webhook vérifié ou consultation serveur.
7. Suit les statuts « paiement en attente », « paiement sécurisé », « prestation confirmée », « reversement en cours ».
8. Confirme la fin, ouvre un litige si besoin, puis laisse un avis après libération des fonds.

## Prestataire

1. S'inscrit, crée son profil professionnel et transmet les informations nécessaires à la vérification.
2. Attend la validation manuelle ; un profil non vérifié n'apparaît pas dans la recherche.
3. Répond aux demandes ; le serveur applique le quota mensuel de quatre réponses gratuites.
4. Consulte le statut de paiement sans pouvoir le modifier.
5. Intervient seulement après confirmation de paiement, échange avec le client et peut demander la confirmation de fin.
6. Reçoit le reversement via un adaptateur lorsque le processus est juridiquement et techniquement autorisé.

## Litige et support

- Une des deux parties peut ouvrir un litige avant libération ; les fonds restent bloqués.
- L'équipe examine les éléments, consigne l'auteur, l'heure, la décision et sa justification.
- Les issues possibles sont libération, remboursement ou partage, uniquement via opérations financières idempotentes.

## Réseau instable

- Afficher le dernier état synchronisé et l'heure de mise à jour.
- Ne pas afficher un paiement réussi avant confirmation serveur.
- Conserver les brouillons localement de manière prudente ; éviter la duplication d'envoi via clé d'idempotence.
- Proposer une action explicite de réessai, sans masquer les erreurs.
