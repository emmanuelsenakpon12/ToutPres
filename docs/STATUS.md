# État du projet

Dernière mise à jour : 2026-12-02

## Phases

| Phase | État | Livré / validation |
|---|---|---|
| 0 — Fondations, documents et CI | Partielle | Documentation produit, juridique, données, API et design ; README, Docker Compose, Dockerfile, `.env.example` et workflow CI. API et PostgreSQL/PostGIS démarrés localement via Docker. La CI distante n'a pas été exécutée. |
| 1 — API, utilisateurs et authentification | Livrée | Utilisateur téléphone/rôle, OTP haché et limité dans le temps, limitation d'essais, JWT, profil et adaptateur SMS console. Tests API passants. |
| 2 — Services, recherche et demandes | Livrée | Catégories, recherche PostGIS des prestataires vérifiés, demandes client, consultation par les prestataires et protection des coordonnées précises. Tests API passants. |
| 3 — Propositions, quota, acceptation et conversation | Partielle | Propositions tarifées en FCFA, quota mensuel, acceptation atomique créant commande et conversation, messagerie. Notifications push/SMS de secours et facturation d'abonnement non livrées. |
| 4 — Paiement, grand livre, litiges et remboursements | Partielle | Paiement mock limité au mode debug, lien de démonstration, webhook HMAC/idempotent, grand livre, confirmation, auto-confirmation par commande Django, litiges, remboursements et reversements simulés. Aucun fournisseur réel ni traitement durable asynchrone. Couverture de `finance.py` : 100 %. |
| 5 — Avis, abonnements, modération et données personnelles | Partielle | Avis après libération, signalements, export/anonymisation, gestion admin des abonnements et résolution auditée des litiges. Parcours de modération et traitement des abonnements payants à compléter. |
| 6 — Application mobile | Partielle | Parcours Expo en français : authentification, recherche, demandes/propositions, commandes, paiement mock, conversations et profil/confidentialité. Build web réussi ; parcours Android et couverture de tests mobile restent limités. |
| 7 — Finitions et préparation au déploiement | À faire | Build Android/EAS, tests sur appareil d'entrée de gamme, audit d'accessibilité, icônes et écran de démarrage finaux restent à faire. Aucun déploiement n'a été effectué. |

## Validation observée

- API : `ruff check .` réussi ; `pytest` : 60 tests réussis, couverture totale 93,09 % ; `finance.py` couvert à 100 %.
- OpenAPI : `manage.py spectacular` a régénéré `docs/api/openapi.yaml` sans erreur de schéma. L'avertissement restant concerne GDAL 3.6.2 et sa protection contre les références spatiales malveillantes.
- Mobile (Node 24.23.0) : `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm test` (4 suites, 11 tests réussis) et `npx expo export --platform web` réussis. Les boutons de navigation sont désormais réels (ancien `Link asChild` sur `View` / `Pressable` remplacé par `src/ui/Button.tsx`) ; vérifié dans le navigateur (« Mes demandes » ouvre `/requests`).
- Le build, les migrations et les tests API ont été validés dans les conteneurs Docker avec PostgreSQL/PostGIS. La CI GitHub n'a pas été exécutée.
- La validation mobile a été refaite avec Node 24.23.0 (version portable). Node 26 reste installé sur la machine ; la CI doit utiliser Node 24.
- `npm audit` : 0 vulnérabilité. Corrigé par des `overrides` (`minimatch` ≥ 11.0.10, `glob` ^14.0.6), sans rétrograder Expo. Jest 30 est désormais la seule version déclarée (en devDependencies) avec `@types/jest`.

## Dépendances externes / décisions requises avant production

- Comptes et contrats Mobile Money pour collecte et décaissement, avec un prestataire habilité.
- Avis juridique béninois/BCEAO/UEMOA sur la détention ou le cantonnement de fonds et les flux de paiement.
- Choix définitif des règles d'annulation et de frais après revue juridique et commerciale.
- Photos réelles et autorisées de Cotonou / des prestataires.
- Choix de l'environnement et de la région d'hébergement ; aucun déploiement n'est autorisé dans ce travail.
- Accès aux clés SMS, push et paiement pour les environnements appropriés, jamais dans le dépôt.

## Risques principaux

- Risque juridique et financier élevé si la plateforme reçoit ou conserve des fonds sans partenaire et statut conformes.
- Les webhooks, retries, alertes et rapprochements opérateurs nécessitent une intégration durable et éprouvée.
- Risque de fraude, faux prestataires, litiges et contournement de la plateforme.
- Démarrage à froid de la marketplace et précision des adresses / géolocalisation.
- Disponibilité réseau et coût de données pour les appareils d'entrée de gamme.
- Les parcours Android et la CI distante ne sont pas validés ; GDAL signale un avertissement de sécurité restant.

## Valeurs par défaut

Voir [`DECISIONS.md`](DECISIONS.md) pour les choix documentés et leurs raisons. En particulier : commission 10 %, quatre réponses gratuites par mois, auto-confirmation après 72 heures, expiration du lien de paiement après 60 minutes et frais de gestion proposés à 10 % ; ces paramètres restent à valider avant production.
