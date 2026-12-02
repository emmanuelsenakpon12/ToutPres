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

## Tâches temporelles (procédure, non exécutée)

- Commande idempotente : `python manage.py run_scheduled_jobs`. Elle enchaîne le réexamen sans démarrage, le remboursement automatique, l'auto-confirmation 72 h après démarrage et l'envoi des SMS de secours.
- En local, le service `scheduler` de `docker-compose.yml` l'exécute chaque minute. En production, un planificateur équivalent (cron, tâche planifiée de l'hébergeur) doit le faire, avec journalisation de chaque exécution et alerte si elle échoue.
- L'état de la base décide : un déclenchement manqué est rattrapé à l'exécution suivante, sans double traitement.
- Limite : ce n'est pas une file durable. Les webhooks restent traités de façon synchrone et idempotente ; une file Redis/Celery reste à brancher et à tester avant toute garantie de délai.
