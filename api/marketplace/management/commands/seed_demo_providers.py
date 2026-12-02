"""Crée quelques prestataires vérifiés de démonstration pour l'environnement local.

Idempotent : relancer la commande ne crée pas de doublons. Ne contacte aucun service externe.
"""

from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from marketplace.models import Category, ProviderProfile, User

DEMO_PROVIDERS = [
    # (téléphone, nom affiché, catégorie, longitude, latitude, zone publique)
    ("+22997100001", "Kossi Plomberie", "plomberie", 2.4183, 6.3654, "Cotonou · Akpakpa"),
    ("+22997100002", "Aïcha Ménage Pro", "menage", 2.4290, 6.3702, "Cotonou · Cadjehoun"),
    ("+22997100003", "Serge Électricité", "electricite", 2.4011, 6.3580, "Cotonou · Gbégamey"),
    ("+22997100004", "Fidèle Jardinage", "jardinage", 2.4350, 6.3620, "Cotonou · Fidjrossè"),
]


class Command(BaseCommand):
    help = "Crée des prestataires vérifiés de démonstration (local uniquement)."

    @transaction.atomic
    def handle(self, *args, **options):
        created = 0
        for phone, name, category_slug, lng, lat, area in DEMO_PROVIDERS:
            try:
                category = Category.objects.get(slug=category_slug)
            except Category.DoesNotExist as exc:
                raise CommandError(
                    f"Catégorie absente : {category_slug}. Chargez les catégories d'abord."
                ) from exc

            user, user_created = User.objects.get_or_create(
                phone_number=phone,
                defaults={"role": User.Role.PROVIDER, "is_active": True, "is_phone_verified": True},
            )
            profile, _ = ProviderProfile.objects.update_or_create(
                user=user,
                defaults={
                    "display_name": name,
                    "description": "Profil de démonstration.",
                    "verification_status": ProviderProfile.VerificationStatus.VERIFIED,
                    "location": Point(lng, lat, srid=4326),
                    "public_area": area,
                },
            )
            profile.categories.set([category])
            created += int(user_created)

        self.stdout.write(
            self.style.SUCCESS(
                f"{len(DEMO_PROVIDERS)} prestataires de démonstration prêts "
                f"({created} nouveaux)."
            )
        )
