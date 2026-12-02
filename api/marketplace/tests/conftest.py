import pytest

from marketplace.models import Category, Conversation, Order, Proposal, ServiceRequest, User


@pytest.fixture(autouse=True)
def enable_mock_payments(settings):
    settings.DEBUG = True
    settings.PAYMENT_BACKEND = "mock"


@pytest.fixture
def accepted_order():
    client_user = User.objects.create_user(phone_number="+22911111111", role=User.Role.CLIENT)
    provider = User.objects.create_user(phone_number="+22922222222", role=User.Role.PROVIDER)
    category, _ = Category.objects.get_or_create(
        slug="plomberie",
        defaults={"name": "Plomberie"},
    )
    service_request = ServiceRequest.objects.create(
        client=client_user,
        category=category,
        title="Réparer une fuite",
        description="Le robinet fuit dans la cuisine.",
        public_area="Cotonou",
        status=ServiceRequest.Status.ACCEPTED,
    )
    proposal = Proposal.objects.create(
        request=service_request,
        provider=provider,
        message="Je peux intervenir demain.",
        price_xof=15000,
        status=Proposal.Status.ACCEPTED,
    )
    order = Order.objects.create(
        request=service_request,
        proposal=proposal,
        client=client_user,
        provider=provider,
        amount_xof=proposal.price_xof,
        commission_xof=1500,
    )
    Conversation.objects.create(
        request=service_request,
        client=client_user,
        provider=provider,
    )
    return order
