# Paiement, grand livre et litiges

## Avertissement de conformité

Ce document décrit un flux cible. Il n'autorise pas ToutPrès à collecter, cantonner ou détenir des fonds. L'activation réelle requiert une validation juridique béninoise BCEAO/UEMOA, un prestataire de paiement habilité, des contrats de collecte/décaissement et un rapprochement opérationnel. En local, les adaptateurs sont simulés.

## État de l'implémentation actuelle

- L'acceptation crée une commande et un message système contenant un lien de paiement de démonstration.
- Le backend mock est limité à `DEBUG` et à `PAYMENT_BACKEND=mock`. La simulation passe par le webhook signé ; le client mobile ne peut pas déclarer lui-même un paiement réussi.
- Le grand livre, les litiges, les remboursements et les reversements simulés sont implémentés et testés. La couverture de `finance.py` est de 100 %.
- L'auto-confirmation existe sous forme de commande Django, mais aucun ordonnanceur ni worker durable n'est configuré. Les retries, alertes et rapprochements ne sont donc pas automatisés.
- Aucun envoi push/SMS de secours ni appel à un opérateur Mobile Money n'est actif. Les reversements sont simulés depuis l'administration.

## États de commande

`awaiting_payment` → `paid_held` → `service_confirmed` → `payout_pending` → `payout_sent`

Branches : `cancelled`, `refund_pending`, `refunded`, `disputed`, `partially_refunded`, `payout_failed`. Toute transition est contrôlée côté serveur et inscrite à l'audit.

## Parcours cible

1. À l'acceptation de la proposition, créer une commande au prix accepté et calculer la commission depuis la configuration serveur.
2. Créer un lien expirant, publier une notification in-app et tenter push/SMS via adaptateurs.
3. Ne marquer payé qu'après webhook signé vérifié ou vérification serveur de la transaction. Un callback mobile ne fait jamais foi.
4. Poster les écritures équilibrées dans le grand livre. Le montant retenu est dérivé des écritures, jamais d'un champ saisi.
5. Autoriser l'intervention après confirmation de collecte.
6. À la confirmation client, ou auto-confirmation après le délai configurable de 72 h hors litige, créer un décaissement pour le prestataire net de commission.
7. Traiter les décaissements de façon asynchrone, avec idempotence, reprises bornées, alerte et rapprochement. Un échec laisse les fonds retenus.
8. Un litige bloque le paiement jusqu'à décision d'un opérateur autorisé. Toute décision doit inclure son motif et son auteur.

## Annulation / remboursement

- Avant paiement : annulation libre.
- Après paiement et avant intervention : remboursement total si le prestataire annule ou ne se présente pas.
- Annulation client après paiement : proposition par défaut de frais de gestion de 10 %, configurable et à valider juridiquement.
- Tout remboursement est une opération idempotente via l'adaptateur approprié, jamais une simple mutation de statut.

## Modèle de grand livre

- Chaque événement financier produit au moins deux lignes de même devise, débits égaux aux crédits.
- Montants entiers en FCFA ; aucun flottant.
- Les événements de webhook sont enregistrés avec identifiant fournisseur unique et résultat de validation.
- Contrainte d'unicité sur les clés d'idempotence ; même événement rejoué ne crée pas de deuxième écriture.
- L'audit trace qui, quand, quoi, pourquoi, la commande et la référence d'opérateur sans stocker de données sensibles inutiles.

## Sécurité opérationnelle

- Vérification de signature en temps constant selon les spécifications du fournisseur ; rejet et journalisation des signatures invalides, sans données personnelles.
- Transaction base de données pour enregistrer l'événement, les lignes comptables et l'état métier.
- File durable pour traitement asynchrone, tâches rejouables et processus de rapprochement.
- Seuls les comptes financiers habilités peuvent décider une libération/remboursement ; séparation des rôles et audit.

## Tests obligatoires

Collecte confirmée, doublon webhook, signature invalide, auto-confirmation, litige remboursé/libéré, virement échoué puis repris, annulation avec/sans remboursement, et impossibilité de libérer deux fois.
