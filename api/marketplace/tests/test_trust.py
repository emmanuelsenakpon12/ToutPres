from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from marketplace.models import (
    Category,
    Proposal,
    ProviderProfile,
    ProviderSubscription,
    ServiceRequest,
    User,
)

pytestmark = pytest.mark.django_db


def create_request(client_user, category, title):
    return ServiceRequest.objects.create(
        client=client_user,
        category=category,
        title=title,
        description="Besoin d'une intervention de proximité.",
        public_area="Cotonou",
    )


def test_provider_can_edit_public_fields_but_not_verification_status():
    provider = User.objects.create_user(phone_number="+22955550001", role=User.Role.PROVIDER)
    ProviderProfile.objects.create(
        user=provider,
        display_name="Ancien nom",
        verification_status=ProviderProfile.VerificationStatus.PENDING,
    )
    client = APIClient()
    client.force_authenticate(provider)

    response = client.patch(
        "/api/provider-profile/",
        {
            "display_name": "Nouveau nom",
            "description": "Plombier à Cotonou.",
            "public_area": "Cotonou",
            "verification_status": "verified",
        },
        format="json",
    )

    assert response.status_code == 200
    profile = ProviderProfile.objects.get(user=provider)
    assert profile.display_name == "Nouveau nom"
    assert profile.verification_status == ProviderProfile.VerificationStatus.PENDING


def test_active_provider_subscription_removes_monthly_proposal_limit():
    client_user = User.objects.create_user(phone_number="+22955550002", role=User.Role.CLIENT)
    provider = User.objects.create_user(phone_number="+22955550003", role=User.Role.PROVIDER)
    ProviderProfile.objects.create(
        user=provider,
        display_name="Prestataire vérifié",
        verification_status=ProviderProfile.VerificationStatus.VERIFIED,
    )
    category, _ = Category.objects.get_or_create(
        slug="cours",
        defaults={"name": "Cours"},
    )

    for index in range(4):
        request = create_request(client_user, category, f"Demande {index}")
        Proposal.objects.create(
            request=request,
            provider=provider,
            message="Disponible.",
            price_xof=10000,
        )
    next_request = create_request(client_user, category, "Demande supplémentaire")
    now = timezone.now()
    ProviderSubscription.objects.create(
        provider=provider,
        status=ProviderSubscription.Status.ACTIVE,
        monthly_price_xof=0,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=30),
    )
    client = APIClient()
    client.force_authenticate(provider)

    response = client.post(
        f"/api/requests/{next_request.pk}/proposals/",
        {"message": "Je peux intervenir.", "price_xof": 12000},
        format="json",
    )

    assert response.status_code == 201
    assert Proposal.objects.filter(provider=provider).count() == 5
