import pytest
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient

from marketplace.models import (
    Category,
    Conversation,
    Message,
    Proposal,
    ProviderProfile,
    ServiceRequest,
    User,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def category():
    category, _ = Category.objects.get_or_create(
        slug="plomberie",
        defaults={"name": "Plomberie"},
    )
    return category


@pytest.fixture
def client_user():
    return User.objects.create_user(phone_number="+22912345678", role=User.Role.CLIENT)


def test_categories_are_public_and_only_active_categories_are_listed(client, category):
    inactive, _ = Category.objects.get_or_create(
        slug="cours",
        defaults={"name": "Cours"},
    )
    inactive.is_active = False
    inactive.save(update_fields=["is_active"])

    response = client.get("/api/categories/")

    assert response.status_code == 200
    slugs = [item["slug"] for item in response.data]
    assert category.slug in slugs
    assert inactive.slug not in slugs


def test_client_can_publish_a_request_without_sharing_precise_location(
    client,
    client_user,
    category,
):
    client.force_authenticate(client_user)

    response = client.post(
        "/api/requests/",
        {
            "category": category.pk,
            "title": "Réparer un robinet",
            "description": "Le robinet fuit depuis hier matin.",
            "public_area": "Cotonou, Fidjrossè",
            "latitude": 6.35,
            "longitude": 2.4,
        },
        format="json",
    )

    assert response.status_code == 201
    saved_request = ServiceRequest.objects.get()
    assert saved_request.client == client_user
    assert saved_request.location.x == pytest.approx(2.4)
    assert saved_request.location.y == pytest.approx(6.35)
    assert "latitude" not in response.data
    assert "longitude" not in response.data


def test_provider_cannot_publish_client_request(client, category):
    provider = User.objects.create_user(phone_number="+22987654321", role=User.Role.PROVIDER)
    client.force_authenticate(provider)

    response = client.post(
        "/api/requests/",
        {
            "category": category.pk,
            "title": "Réparer un robinet",
            "description": "Le robinet fuit depuis hier matin.",
            "public_area": "Cotonou",
        },
        format="json",
    )

    assert response.status_code == 403
    assert ServiceRequest.objects.count() == 0


def test_client_sees_only_own_requests(client, category):
    first_client = User.objects.create_user(phone_number="+22911111111", role=User.Role.CLIENT)
    second_client = User.objects.create_user(phone_number="+22922222222", role=User.Role.CLIENT)
    ServiceRequest.objects.create(
        client=first_client,
        category=category,
        title="Demande privée",
        description="Besoin d'une réparation.",
        public_area="Cotonou",
    )
    client.force_authenticate(second_client)

    response = client.get("/api/requests/")

    assert response.status_code == 200
    assert response.data == []


def test_verified_provider_can_browse_open_requests_without_private_coordinates(
    client,
    category,
):
    provider = User.objects.create_user(phone_number="+22922222223", role=User.Role.PROVIDER)
    ProviderProfile.objects.create(
        user=provider,
        display_name="Prestataire vérifié",
        verification_status=ProviderProfile.VerificationStatus.VERIFIED,
    )
    request = ServiceRequest.objects.create(
        client=User.objects.create_user(phone_number="+22922222224", role=User.Role.CLIENT),
        category=category,
        title="Réparation",
        description="Besoin de réparer une porte.",
        public_area="Cotonou",
        location=Point(2.4, 6.35, srid=4326),
    )
    client.force_authenticate(provider)

    response = client.get("/api/requests/")

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["id"] == str(request.pk)
    assert "location" not in response.data[0]
    assert "latitude" not in response.data[0]


def test_provider_search_excludes_unverified_profiles_and_private_fields(client, category):
    verified_user = User.objects.create_user(phone_number="+22933333333", role=User.Role.PROVIDER)
    verified = ProviderProfile.objects.create(
        user=verified_user,
        display_name="Koffi Services",
        public_area="Cotonou",
        location=Point(2.4, 6.35, srid=4326),
        verification_status=ProviderProfile.VerificationStatus.VERIFIED,
    )
    verified.categories.add(category)
    pending_user = User.objects.create_user(phone_number="+22944444444", role=User.Role.PROVIDER)
    ProviderProfile.objects.create(
        user=pending_user,
        display_name="Profil en attente",
        public_area="Cotonou",
        verification_status=ProviderProfile.VerificationStatus.PENDING,
    )

    response = client.get("/api/providers/?category=plomberie&latitude=6.35&longitude=2.4")

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["id"] == verified.pk
    assert "location" not in response.data[0]
    assert "phone_number" not in response.data[0]


@pytest.fixture
def verified_provider(category):
    user = User.objects.create_user(phone_number="+22955555555", role=User.Role.PROVIDER)
    profile = ProviderProfile.objects.create(
        user=user,
        display_name="Plomberie Koffi",
        verification_status=ProviderProfile.VerificationStatus.VERIFIED,
    )
    profile.categories.add(category)
    return user


@pytest.fixture
def service_request(client_user, category):
    return ServiceRequest.objects.create(
        client=client_user,
        category=category,
        title="Réparer une fuite",
        description="Le robinet fuit dans la cuisine.",
        public_area="Cotonou",
    )


def test_verified_provider_can_send_one_proposal_with_server_owned_fields(
    client,
    verified_provider,
    service_request,
):
    client.force_authenticate(verified_provider)

    response = client.post(
        f"/api/requests/{service_request.pk}/proposals/",
        {"message": "Je peux intervenir demain.", "price_xof": 15000, "status": "accepted"},
        format="json",
    )

    assert response.status_code == 201
    proposal = Proposal.objects.get()
    assert proposal.provider == verified_provider
    assert proposal.request == service_request
    assert proposal.price_xof == 15000
    assert proposal.status == Proposal.Status.PENDING


def test_unverified_provider_cannot_send_proposal(client, service_request):
    provider = User.objects.create_user(phone_number="+22966666666", role=User.Role.PROVIDER)
    client.force_authenticate(provider)

    response = client.post(
        f"/api/requests/{service_request.pk}/proposals/",
        {"message": "Disponible.", "price_xof": 15000},
        format="json",
    )

    assert response.status_code == 403
    assert Proposal.objects.count() == 0


def test_proposal_price_must_be_a_positive_integer(client, verified_provider, service_request):
    client.force_authenticate(verified_provider)

    response = client.post(
        f"/api/requests/{service_request.pk}/proposals/",
        {"message": "Disponible.", "price_xof": 0},
        format="json",
    )

    assert response.status_code == 400
    assert Proposal.objects.count() == 0


def test_provider_is_limited_to_four_proposals_per_month(
    client,
    verified_provider,
    service_request,
    category,
):
    for index in range(4):
        request = (
            service_request
            if index == 0
            else ServiceRequest.objects.create(
                client=service_request.client,
                category=category,
                title=f"Demande {index}",
                description="Une description suffisamment longue.",
                public_area="Cotonou",
            )
        )
        Proposal.objects.create(
            request=request,
            provider=verified_provider,
            message="Disponible.",
            price_xof=15000,
        )
    fifth_request = ServiceRequest.objects.create(
        client=service_request.client,
        category=category,
        title="Cinquième demande",
        description="Une description suffisamment longue.",
        public_area="Cotonou",
    )
    client.force_authenticate(verified_provider)

    response = client.post(
        f"/api/requests/{fifth_request.pk}/proposals/",
        {"message": "Disponible.", "price_xof": 15000},
        format="json",
    )

    assert response.status_code == 403
    assert Proposal.objects.count() == 4


def test_only_request_owner_can_accept_proposal_and_acceptance_opens_conversation(
    client,
    verified_provider,
    service_request,
):
    proposal = Proposal.objects.create(
        request=service_request,
        provider=verified_provider,
        message="Je peux intervenir demain.",
        price_xof=15000,
    )
    client.force_authenticate(service_request.client)

    response = client.post(f"/api/proposals/{proposal.pk}/accept/")

    assert response.status_code == 200
    service_request.refresh_from_db()
    proposal.refresh_from_db()
    assert service_request.status == ServiceRequest.Status.ACCEPTED
    assert proposal.status == Proposal.Status.ACCEPTED
    assert Conversation.objects.get(request=service_request).provider == verified_provider

    second_attempt = client.post(f"/api/proposals/{proposal.pk}/accept/")
    assert second_attempt.status_code == 409
    assert Conversation.objects.filter(request=service_request).count() == 1


def test_unrelated_client_cannot_accept_another_clients_proposal(
    client,
    verified_provider,
    service_request,
):
    proposal = Proposal.objects.create(
        request=service_request,
        provider=verified_provider,
        message="Je peux intervenir demain.",
        price_xof=15000,
    )
    other_client = User.objects.create_user(phone_number="+22977777777", role=User.Role.CLIENT)
    client.force_authenticate(other_client)

    response = client.post(f"/api/proposals/{proposal.pk}/accept/")

    assert response.status_code == 404
    assert Proposal.objects.get(pk=proposal.pk).status == Proposal.Status.PENDING
    assert Conversation.objects.count() == 0


@pytest.fixture
def conversation(service_request, verified_provider):
    return Conversation.objects.create(
        request=service_request,
        client=service_request.client,
        provider=verified_provider,
    )


def test_conversation_list_is_limited_to_participants(
    client,
    conversation,
    verified_provider,
    service_request,
):
    outsider = User.objects.create_user(phone_number="+22988888888", role=User.Role.CLIENT)
    client.force_authenticate(outsider)
    assert client.get("/api/conversations/").data == []

    client.force_authenticate(service_request.client)
    client_list = client.get("/api/conversations/")
    assert client_list.status_code == 200
    assert len(client_list.data) == 1
    assert client_list.data[0]["request_id"] == str(service_request.pk)
    assert client_list.data[0]["counterpart_name"] == "Plomberie Koffi"
    assert "phone_number" not in client_list.data[0]

    client.force_authenticate(verified_provider)
    provider_list = client.get("/api/conversations/")
    assert provider_list.status_code == 200
    assert provider_list.data[0]["counterpart_name"] == "Client"


def test_conversation_participant_can_read_and_send_messages(
    client,
    conversation,
    service_request,
):
    existing = Message.objects.create(
        conversation=conversation,
        sender=service_request.client,
        body="Bonjour, êtes-vous disponible demain ?",
    )
    client.force_authenticate(conversation.provider)
    messages_url = f"/api/conversations/{conversation.pk}/messages/"

    response = client.get(messages_url)
    assert response.status_code == 200
    assert response.data[0]["id"] == existing.pk

    sent = client.post(
        messages_url,
        {"body": "Oui, je peux passer demain matin.", "sender": service_request.client.pk},
        format="json",
    )
    assert sent.status_code == 201
    message = Message.objects.order_by("-created_at").first()
    assert message.sender == conversation.provider
    assert message.body == "Oui, je peux passer demain matin."
    assert "sender" not in sent.data


def test_non_participant_cannot_read_or_send_conversation_messages(
    client,
    conversation,
):
    outsider = User.objects.create_user(phone_number="+22999999999", role=User.Role.CLIENT)
    client.force_authenticate(outsider)
    messages_url = f"/api/conversations/{conversation.pk}/messages/"

    assert client.get(messages_url).status_code == 404
    assert client.post(messages_url, {"body": "Message non autorisé."}).status_code == 404
    assert Message.objects.count() == 0


def test_blank_conversation_messages_are_rejected(client, conversation):
    client.force_authenticate(conversation.client)

    response = client.post(
        f"/api/conversations/{conversation.pk}/messages/",
        {"body": "   "},
        format="json",
    )

    assert response.status_code == 400
    assert Message.objects.count() == 0
