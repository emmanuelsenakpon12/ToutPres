import pytest
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient

from marketplace.models import Category, ProviderProfile, User

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def verified_provider():
    user = User.objects.create_user(phone_number="+22933333333", role=User.Role.PROVIDER)
    profile = ProviderProfile.objects.create(
        user=user,
        display_name="Kossi Plomberie",
        description="Dépannage et installation.",
        verification_status=ProviderProfile.VerificationStatus.VERIFIED,
        location=Point(2.4183, 6.3654, srid=4326),
        public_area="Cotonou · Akpakpa",
    )
    category, _ = Category.objects.get_or_create(slug="plomberie", defaults={"name": "Plomberie"})
    profile.categories.set([category])
    return profile


def test_verified_provider_profile_is_public_and_shows_reputation(api, verified_provider):
    response = api.get(f"/api/providers/{verified_provider.pk}/")

    assert response.status_code == 200
    data = response.data
    assert data["display_name"] == "Kossi Plomberie"
    assert data["public_area"] == "Cotonou · Akpakpa"
    assert data["rating_average"] is None
    assert data["rating_count"] == 0
    assert data["completed_jobs_count"] == 0
    assert data["realisations"] == []
    assert data["reviews"] == []
    assert [c["slug"] for c in data["categories"]] == ["plomberie"]


def test_profile_never_exposes_phone_or_precise_location(api, verified_provider):
    response = api.get(f"/api/providers/{verified_provider.pk}/")

    body = str(response.data)
    assert "+22933333333" not in body
    assert "location" not in response.data
    assert "phone_number" not in response.data


def test_unverified_provider_profile_is_not_found(api, verified_provider):
    verified_provider.verification_status = ProviderProfile.VerificationStatus.PENDING
    verified_provider.save(update_fields=["verification_status"])

    response = api.get(f"/api/providers/{verified_provider.pk}/")

    assert response.status_code == 404


def test_completed_work_and_reviews_are_shown_without_private_details(api, accepted_order):
    from django.utils import timezone

    from marketplace.models import Order, ProviderProfile, Review

    provider = accepted_order.provider
    profile = ProviderProfile.objects.create(
        user=provider,
        display_name="Serge Plomberie",
        verification_status=ProviderProfile.VerificationStatus.VERIFIED,
        public_area="Cotonou · Akpakpa",
    )
    accepted_order.status = Order.Status.SERVICE_CONFIRMED
    accepted_order.service_confirmed_at = timezone.now()
    accepted_order.save(update_fields=["status", "service_confirmed_at"])
    Review.objects.create(
        order=accepted_order,
        author=accepted_order.client,
        recipient=provider,
        rating=4,
        comment="Travail propre et ponctuel.",
    )

    response = api.get(f"/api/providers/{profile.pk}/")

    assert response.status_code == 200
    data = response.data
    assert data["completed_jobs_count"] == 1
    assert data["realisations"][0]["category"] == "Plomberie"
    assert data["rating_average"] == 4.0
    assert data["rating_count"] == 1
    assert data["reviews"][0]["author_name"] == "Client"
    assert data["reviews"][0]["comment"] == "Travail propre et ponctuel."
    # Le titre de la demande et le téléphone du client ne doivent jamais apparaître.
    body = str(data)
    assert "Réparer une fuite" not in body
    assert accepted_order.client.phone_number not in body
