# Modèle de données (cible)

Les identifiants sont UUID ; les dates sont stockées en UTC et présentées en `Africa/Porto-Novo`. Toutes les sommes sont des entiers en XOF/FCFA.

| Entité | Champs essentiels / invariants |
|---|---|
| User | téléphone unique `+229########`, état actif, rôle(s), dates. Code OTP stocké uniquement haché et expirant. |
| ClientProfile | utilisateur, nom d'affichage, zone et point GeoDjango privé. |
| ProviderProfile | utilisateur, description, catégories, statut `pending/verified/suspended`, zone publique approximative, coordonnées privées, téléphone de décaissement protégé. |
| Category | nom, slug, active, ordre d'affichage. |
| ServiceRequest | client, catégorie, titre, description, statut, échéance, point privé, quartier public approximatif. |
| Proposal | demande, prestataire, message, prix entier FCFA, statut ; une seule proposition acceptée par demande. |
| Conversation / Message | conversation attachée à la demande, participants autorisés uniquement, messages horodatés. |
| Order | demande et proposition acceptées, parties, montant brut, commission calculée serveur, statut dérivé du flux financier, échéance. |
| PaymentAttempt | commande, fournisseur, clé idempotence, référence externe, montant, état ; aucune donnée d'authentification fournisseur. |
| EscrowLedgerEntry | commande, compte, débit/crédit entiers positifs, devise, événement source unique, date ; écritures équilibrées. |
| Payout / Refund | commande, montant, clé idempotence, état asynchrone, référence fournisseur et tentatives. |
| Dispute | commande, auteur, motif, état, résolution motivée, arbitre et horodatages. |
| Review | demande, auteur, destinataire, note et commentaire ; uniquement après libération, une par demande/auteur. |
| Subscription | prestataire, plan configurable, période, état ; prix placeholder tant que non approuvé. |
| Notification | utilisateur, canal, type, données minimales, état et tentatives. |
| AuditEvent | acteur, action, cible, motif, horodatage et données minimisées, notamment pour opérations financières. |

## Confidentialité géographique

La géométrie précise reste accessible aux parties autorisées et au système uniquement. Les requêtes publiques renvoient quartier ou distance arrondie. Index GiST sur les géométries pour la recherche rayon ; contrôle d'accès objet avant toute lecture de coordonnées.

## Suppression et export

Prévoir export de données personnelles et anonymisation/suppression selon obligations de conservation. Les écritures financières et audit légalement conservables doivent être dissociées des informations directement identifiantes lorsque requis ; les durées exactes attendent un avis juridique.
