# ToutPrès

ToutPrès est une marketplace de services de proximité pensée pour le Bénin. Le dépôt est initialisé depuis un dossier ne contenant que deux visuels de référence ; les documents de cadrage constituent donc le premier livrable.

## Structure

- `api/` : API Django REST, GeoDjango, PostgreSQL/PostGIS.
- `mobile/` : application React Native / Expo en TypeScript strict.
- `docs/` : cadrage produit, contrats, décisions, conception et exploitation.
- `infra/` : fichiers d'infrastructure.

## Prérequis

- Docker Desktop et Docker Compose
- Node.js et npm (version prise en charge par l'Expo SDK retenu)
- Python 3.12 pour le développement local hors conteneur

## Démarrage local

1. Copier `.env.example` vers `.env` et adapter les valeurs locales.
2. Lancer `docker compose up --build`.
3. Créer un superutilisateur dans le conteneur API avec `docker compose exec api python manage.py createsuperuser`.
4. L'API est disponible sur `http://localhost:8000`; le schéma OpenAPI sur `/api/schema/` et Swagger sur `/api/docs/`.

Le mode SMS de développement écrit les codes dans la sortie du serveur. Aucun SMS réel, paiement réel ou déploiement de production n'est effectué par ce dépôt.

## Tests et qualité

- API : `docker compose exec api pytest`
- API lint : `docker compose exec api ruff check .`
- Mobile : `cd mobile; npm ci; npm test; npm run lint; npm run typecheck`

Les scripts et fonctionnalités seront ajoutés par tranches ; consulter [`docs/STATUS.md`](docs/STATUS.md) pour distinguer ce qui est livré de ce qui reste à faire.

## Configuration

Les variables documentées et leurs valeurs factices sont dans `.env.example`. Ne jamais y placer de vrais secrets. Voir [`docs/ops/deployment.md`](docs/ops/deployment.md).

## Conformité financière

Le grand livre et les adaptateurs de paiement sont conçus pour des tests et une intégration future. La détention de fonds pour compte de tiers ne doit pas être activée en production avant validation juridique et contractualisation avec un prestataire de paiement agréé.
