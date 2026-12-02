# Exploitation et déploiement

## Développement

Docker Compose fournit PostgreSQL/PostGIS et l'API. Les adaptateurs par défaut sont `console` pour SMS et `mock` pour les paiements. La configuration locale est dans `.env` (non versionné).

## CI

GitHub Actions doit exécuter Ruff, pytest, ESLint, Prettier, TypeScript, Jest et le build Android web/Expo approprié. Les services de CI utilisent uniquement des bases et fournisseurs fictifs. L'Expo SDK courant exige Node.js 24 ou une version explicitement prise en charge ; Node.js 25 présent sur la machine n'est pas compatible.

## Production — non exécutée

Aucun déploiement n'est inclus ou autorisé pour cette livraison. Avant de choisir un hébergeur/région :

- décider résidence et transferts des données avec conseil local ;
- séparer secrets par environnement et stocker dans un coffre de secrets ;
- imposer TLS, sauvegardes chiffrées, restauration testée, contrôle d'accès et rétention ;
- ajouter logs sans PII, métriques, alertes et audit de changements financiers ;
- définir RPO/RTO, astreinte, réponse aux incidents et processus de réconciliation.

## Tâches asynchrones

Le flux cible requiert un worker et un broker durables pour l'auto-confirmation, relances et expiration des liens. Tant qu'aucun système de file n'est configuré et testé, les tâches financières ne doivent pas être considérées comme garanties.
