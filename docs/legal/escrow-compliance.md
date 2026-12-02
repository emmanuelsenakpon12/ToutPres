# Revue juridique et conformité — paiement pour compte de tiers

> Liste de points à faire valider par un conseil juridique béninois et les partenaires compétents. Ce document n'est pas un avis juridique.

## Blocage de mise en production

Ne pas recevoir, conserver, cantonner, libérer ou rembourser de fonds réels au nom d'un utilisateur via un compte de la plateforme tant que l'avis juridique, le schéma contractuel et l'accord du prestataire habilité ne sont pas obtenus. En l'état, le code ne contient aucun appel réel à un opérateur : les adaptateurs Mobile Money (MTN MoMo, Moov Money, Celtiis Cash) lèvent une erreur et les paiements ne fonctionnent qu'en simulation (mode `DEBUG` et backend `mock`).

## Questions à résoudre

1. Le modèle envisagé constitue-t-il un service de paiement, de monnaie électronique, d'agent/distributeur ou une autre activité réglementée ?
2. Quelles exigences BCEAO/UEMOA s'appliquent à l'encaissement, au cantonnement, au transfert, au remboursement et à la lutte contre le blanchiment/financement du terrorisme ?
3. Quel établissement agréé porte chaque étape, détient les fonds et est responsable du rapprochement ?
4. Statut de la détention de fonds pour compte de tiers : la plateforme peut-elle détenir des fonds, même temporairement, ou faut-il un compte de cantonnement tenu par un établissement agréé ?
5. Les opérateurs MTN MoMo, Moov Money et Celtiis Cash autorisent-ils le cas d'usage, les remboursements, les sous-marchands et les reversements ?
6. Quels contrôles KYC/KYB, plafonds, justificatifs, sanctions, déclarations, conservation et audit sont requis ?
7. Qui porte le risque de fraude, chargeback, erreur de bénéficiaire, indisponibilité, litige et insolvabilité ?
8. La commission (10 %), les frais d'annulation proposés (10 %) et le partage des fonds sont-ils autorisés, transparents et contractuellement valides ?
9. Le réexamen sans démarrage (remboursement automatique après 24 h de contestation) et l'auto-confirmation après 72 h de prestation démarrée sont-ils des clauses CGU valides ?
10. Le plafond de 25 000 FCFA pour les nouveaux prestataires (3 prestations réglées) : est-il une condition de protection acceptable, et quelles obligations pèsent si le paiement par étapes est activé ?
11. Quelles obligations de protection des données (conservation des preuves photo, positions approximatives, journal d'audit) et transferts transfrontaliers s'appliquent ?
12. Durée de conservation des écritures financières et des journaux d'audit au Bénin.

## Obligations attendues du partenaire d'encaissement

- Collecte Mobile Money et statut de transaction consultables ; webhooks signés avec rotation de secrets.
- Idempotence des créations de transaction, des remboursements et des reversements.
- Délais, états intermédiaires et procédures de réclamation documentés.
- Rapprochement quotidien entre le grand livre de la plateforme et les relevés de l'opérateur.
- Environnement sandbox et support technique joignable pour les incidents.

## Contrôles techniques en place (simulation)

- Grand livre à partie double en FCFA entiers ; le solde retenu est dérivé des écritures.
- Webhooks : signature HMAC vérifiée en temps constant, événements dédupliqués par identifiant fournisseur, rejet et journalisation des signatures invalides.
- Démarrage de la prestation : code à 4 chiffres stocké haché ; trois erreurs consécutives bloquent la saisie et créent une alerte back-office ; déblocage journalisé avec motif.
- Journal d'audit append-only des actions financières et de sécurité, sans données personnelles ni codes.
- Position du prestataire au démarrage arrondie à 3 décimales (environ 110 m) ; la position précise n'est jamais conservée ni exposée.
- Auto-confirmation et réexamen exécutés par une commande idempotente (`run_scheduled_jobs`) ; l'état de la base décide, pas la planification.

## Limites connues (à communiquer aux utilisateurs et au juriste)

- **Complicité** : un client et un prestataire complices peuvent simuler un démarrage et obtenir une libération. Le code prouve la présence sur place, pas la qualité du travail ni la réalité de la prestation.
- **Qualité** : la photo de fin et l'avis sont des preuves faibles ; un litige reste tranché par le back-office sans expertise technique.
- **Code perdu** : le code de démarrage n'est affiché qu'une fois ; il est régénérable tant que la commande n'est pas démarrée, ce qui invalide l'ancien.
- **Saisie bloquée** : après trois erreurs, seul le back-office peut débloquer ; cela peut retarder une prestation légitime.
- **Paiement par étapes** : non livré. Les commandes au-delà du plafond sont refusées pour les nouveaux prestataires en attendant la décision.
- **Traitement asynchrone** : les tâches temporelles passent par une commande planifiée ; aucune file durable Redis/Celery n'est encore branchée. Un déclenchement manqué est rattrapé à l'exécution suivante, sans double traitement, mais les délais ne sont pas garantis à la minute.
- **Notifications** : aucun service push ni SMS réel n'est branché ; les SMS de secours ne sont pas envoyés en production.

## Contrôles techniques à exiger du partenaire

Spécification de signature webhook, rotation de secrets, idempotency keys, consultation de statut, API de remboursement et de payout, délais/états, procédures de rapprochement, gestion des erreurs, environnement sandbox et mécanisme de support.

## Conditions de déblocage

- Avis écrit du conseil et validation du schéma réglementaire.
- Contrats signés avec le ou les partenaires habilités.
- Comptes marchands et procédures KYC/KYB opérationnelles.
- Revue de sécurité, tests sandbox certifiés et rapprochement financier audité.
- Validation des conditions utilisateur, politique de confidentialité et parcours de réclamation.
- Approbation explicite du responsable de mise en production.
