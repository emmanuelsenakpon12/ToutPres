# État du projet

Dernière mise à jour : 2026-12-02

## État initial

Le dossier de travail contenait deux visuels de référence, sans code, configuration, dépôt Git ou tests préexistants. Les visuels sont conservés sans être utilisés dans l'interface. L'environnement local est Windows ; l'API vise Python 3.12 et PostGIS, et le mobile utilise Expo. Docker est installé mais son moteur n'est pas accessible ; GDAL manque à l'environnement Windows.

## Phases

| Phase | État | Livré / validation |
|---|---|---|
| 0 — Fondations, documents et CI | Partielle | Documents produit, sécurité, juridique, données, API et design ; README, Docker Compose, Dockerfile, `.env.example` et workflow CI créés. Ni CI ni conteneurs n'ont été validés localement. Pas de dépôt Git ; pas de branche ou commit créé. |
| 1 — API, utilisateurs et authentification | Partielle | Modèle utilisateur téléphone/rôle, OTP haché et à durée limitée, limitation d'essais, JWT, profil courant et adaptateur SMS console. Tests écrits ; pytest bloqué avant leur exécution par l'absence de GDAL. L'édition complète des profils n'est pas livrée. |
| 2 — Services, recherche et demandes | Partielle | Catégories, recherche PostGIS de prestataires vérifiés, demandes client et consultation des demandes ouvertes par les prestataires vérifiés ; coordonnées privées absentes des réponses. Tests écrits mais non exécutés localement faute de GDAL/PostGIS. |
| 3 — Propositions, quota, acceptation et conversation | Partielle | Propositions en FCFA, validation de prestataire vérifié, quota configurable de quatre propositions mensuelles, acceptation atomique et création d'une conversation. Tests ciblés écrits ; pas exécutés faute de GDAL. Messagerie, notifications, abonnement et commande créée à l'acceptation restent à faire. |
| 4 — Paiement, grand livre, litiges et remboursements | À faire | Aucun flux financier n'est implémenté. Aucun appel réel à un opérateur n'a été effectué. |
| 5 — Avis, abonnements, modération et données personnelles | À faire | Les avis, signalements, abonnements, export et suppression ne sont pas implémentés. |
| 6 — Application mobile | Partielle | Expo Router, thème depuis les tokens, session sécurisée, authentification OTP, accueil/recherche de prestataires et publication de demande. TypeScript strict, lint, format, tests Jest (2/2) et export web réussis. Parcours prestataire, propositions, conversation, paiements et autres parcours restent à faire. |
| 7 — Finitions et préparation au déploiement | À faire | Pas de build Android/EAS, audit d'accessibilité, mesure de performance sur appareil d'entrée de gamme, icônes ou écran de démarrage finalisés. Aucun déploiement n'a été effectué. |

## Validation observée

- Mobile : `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm test` (2 tests) et `npx expo export --platform web` réussis.
- API : Ruff et `compileall` réussis. Les tests pytest n'atteignent pas l'exécution : Django GIS ne trouve aucune bibliothèque GDAL Windows.
- Environnement : Node.js 25.2.1 est hors des versions déclarées compatibles par Expo / React Native de ce projet ; la CI prévoit Node 24. Utiliser une version supportée pour les prochaines validations.
- La CI GitHub et la migration PostGIS n'ont pas été exécutées dans un environnement Linux/PostGIS. Ne pas considérer les tests API comme verts.
- npm signale 11 vulnérabilités modérées ; elles restent à examiner.

## Dépendances externes / décisions requises avant production

- Comptes et contrats Mobile Money pour collecte et décaissement, avec un prestataire habilité.
- Avis juridique béninois/BCEAO/UEMOA sur la détention ou le cantonnement de fonds et les flux de paiement.
- Choix définitif des règles d'annulation et de frais après revue juridique et commerciale.
- Photos réelles et autorisées de Cotonou / des prestataires.
- Choix de l'environnement et de la région d'hébergement ; aucun déploiement n'est autorisé dans le cadre de ce travail.
- Accès aux clés SMS, push et paiement pour les environnements appropriés, jamais dans le dépôt.

## Risques principaux

- Risque juridique et financier élevé si la plateforme reçoit ou conserve des fonds sans partenaire et statut conformes.
- Dépendance aux webhooks opérateurs, à leurs garanties d'idempotence, aux délais et à la réconciliation.
- Risque de fraude, faux prestataires, litiges et contournement de la plateforme.
- Démarrage à froid de la marketplace et précision des adresses / géolocalisation.
- Disponibilité réseau et coût de données pour les appareils d'entrée de gamme.
- La migration GeoDjango/PostGIS et les nouveaux tests de propositions restent à valider sur Linux avec PostGIS.

## Valeurs par défaut

Voir [`DECISIONS.md`](DECISIONS.md) pour les choix documentés et leurs raisons. En particulier : commission 10 %, quatre réponses gratuites par mois, auto-confirmation après 72 heures et expiration de lien de paiement après 60 minutes ; ces paramètres restent à valider avant production.
