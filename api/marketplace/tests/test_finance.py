import hashlib
import hmac
import json
from datetime import timedelta

import pytest
from django.test import override_settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from marketplace.finance import (
    FinancialConflict,
    _post_ledger,
    auto_confirm_due_services,
    calculate_commission,
    cancel_order,
    confirm_service,
    create_order_for_accepted_proposal,
    create_payment_attempt,
    get_held_balance,
    open_dispute,
    process_payment_webhook,
    record_mock_payout_result,
    resolve_dispute,
    verify_webhook_signature,
)
from marketplace.models import (
    Category,
    Conversation,
    Dispute,
    LedgerEntry,
    LedgerTransaction,
    Order,
    PaymentAttempt,
    PaymentWebhookEvent,
    Payout,
    PrivacyRequest,
    Proposal,
    Refund,
    Review,
    ServiceRequest,
    User,
)

pytestmark = pytest.mark.django_db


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


def create_attempt(order):
    return PaymentAttempt.objects.create(
        order=order,
        amount_xof=order.amount_xof,
        expires_at=timezone.now() + timedelta(minutes=60),
    )


def pay_order(order, *, event_id="test-payment"):
    attempt = create_attempt(order)
    payload = json.dumps(
        {
            "event_id": event_id,
            "provider_reference": str(attempt.provider_reference),
            "amount_xof": attempt.amount_xof,
        },
        separators=(",", ":"),
    ).encode()
    processed = process_payment_webhook(
        event_id=event_id,
        provider_reference=attempt.provider_reference,
        amount_xof=attempt.amount_xof,
        raw_body=payload,
    )
    assert processed is True
    order.refresh_from_db()
    return attempt


def signed_payload(*, event_id, attempt, amount_xof=None):
    payload = json.dumps(
        {
            "event_id": event_id,
            "provider_reference": str(attempt.provider_reference),
            "amount_xof": amount_xof if amount_xof is not None else attempt.amount_xof,
        },
        separators=(",", ":"),
    ).encode()
    signature = hmac.new(
        b"test-webhook-secret",
        payload,
        hashlib.sha256,
    ).hexdigest()
    return payload, signature


def test_accepting_proposal_creates_order_with_server_calculated_commission():
    client = APIClient()
    client_user = User.objects.create_user(phone_number="+22910101010", role=User.Role.CLIENT)
    provider = User.objects.create_user(phone_number="+22920202020", role=User.Role.PROVIDER)
    category, _ = Category.objects.get_or_create(
        slug="electricite",
        defaults={"name": "Électricité"},
    )
    service_request = ServiceRequest.objects.create(
        client=client_user,
        category=category,
        title="Réparer une prise",
        description="La prise ne fonctionne plus.",
        public_area="Cotonou",
    )
    proposal = Proposal.objects.create(
        request=service_request,
        provider=provider,
        message="Disponible demain.",
        price_xof=15000,
    )
    client.force_authenticate(client_user)
    response = client.post(f"/api/proposals/{proposal.pk}/accept/")

    assert response.status_code == 200
    order = Order.objects.get(request=service_request)
    assert response.data["order"]["id"] == str(order.pk)
    assert response.data["order"]["amount_xof"] == 15000
    assert response.data["order"]["commission_xof"] == 1500


def test_payment_attempt_is_client_only_and_posts_a_system_message(accepted_order):
    client = APIClient()
    client.force_authenticate(accepted_order.client)
    response = client.post(
        f"/api/orders/{accepted_order.pk}/payment-attempts/",
        {"amount_xof": 1},
    )

    assert response.status_code == 201
    attempt = PaymentAttempt.objects.get()
    assert response.data["amount_xof"] == 15000
    assert response.data["checkout_url"].endswith(str(attempt.checkout_token))
    message = accepted_order.request.conversation.messages.get()
    assert message.sender is None
    assert message.kind == "payment_link"
    assert message.metadata["payment_attempt_id"] == str(attempt.pk)

    client.force_authenticate(accepted_order.provider)
    assert client.post(f"/api/orders/{accepted_order.pk}/payment-attempts/").status_code == 404


def test_debug_mock_payment_endpoint_marks_paid_only_through_server_webhook(accepted_order):
    client = APIClient()
    client.force_authenticate(accepted_order.client)
    attempt_response = client.post(f"/api/orders/{accepted_order.pk}/payment-attempts/")
    attempt_id = attempt_response.data["id"]

    response = client.post(f"/api/payment-attempts/{attempt_id}/simulate-success/")

    assert response.status_code == 200
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.PAID_HELD
    assert get_held_balance(accepted_order) == 15000
    system_messages = accepted_order.request.conversation.messages.filter(kind="system")
    assert system_messages.count() == 1


@override_settings(PAYMENT_WEBHOOK_SECRET="test-webhook-secret")
def test_signed_webhook_is_idempotent_and_records_balanced_ledger(accepted_order):
    attempt = create_attempt(accepted_order)
    payload, signature = signed_payload(event_id="event-1", attempt=attempt)
    client = APIClient()

    response = client.post(
        "/api/payments/webhook/",
        data=payload,
        content_type="application/json",
        HTTP_X_TOUTPRES_SIGNATURE=signature,
    )
    repeated = client.post(
        "/api/payments/webhook/",
        data=payload,
        content_type="application/json",
        HTTP_X_TOUTPRES_SIGNATURE=signature,
    )

    assert response.status_code == 200
    assert response.data == {"processed": True}
    assert repeated.status_code == 200
    assert repeated.data == {"processed": False}
    assert accepted_order.ledger_transactions.count() == 1
    assert PaymentWebhookEvent.objects.count() == 1
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.PAID_HELD
    assert get_held_balance(accepted_order) == 15000
    entries = LedgerEntry.objects.filter(transaction__order=accepted_order)
    assert sum(entry.amount_xof for entry in entries if entry.side == "debit") == sum(
        entry.amount_xof for entry in entries if entry.side == "credit"
    )


@override_settings(PAYMENT_WEBHOOK_SECRET="test-webhook-secret")
def test_invalid_webhook_signature_does_not_change_payment_state(accepted_order):
    attempt = create_attempt(accepted_order)
    payload, _ = signed_payload(event_id="event-invalid", attempt=attempt)
    client = APIClient()

    response = client.post(
        "/api/payments/webhook/",
        data=payload,
        content_type="application/json",
        HTTP_X_TOUTPRES_SIGNATURE="incorrect",
    )

    assert response.status_code == 401
    assert PaymentWebhookEvent.objects.count() == 0
    assert LedgerTransaction.objects.count() == 0
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.AWAITING_PAYMENT


def test_webhook_rejects_amount_mismatch(accepted_order):
    attempt = create_attempt(accepted_order)
    with pytest.raises(ValidationError):
        process_payment_webhook(
            event_id="wrong-amount",
            provider_reference=attempt.provider_reference,
            amount_xof=1,
            raw_body=b'{"event_id":"wrong-amount"}',
        )

    assert PaymentWebhookEvent.objects.count() == 0
    assert LedgerTransaction.objects.count() == 0


def test_webhook_event_id_cannot_be_reused_with_different_payload(accepted_order):
    attempt = create_attempt(accepted_order)
    pay_order(accepted_order, event_id="reused-event")

    with pytest.raises(ValidationError):
        process_payment_webhook(
            event_id="reused-event",
            provider_reference=attempt.provider_reference,
            amount_xof=attempt.amount_xof,
            raw_body=b"different-payload",
        )


def test_auto_confirmation_releases_once_and_failed_payout_stays_owed(accepted_order):
    pay_order(accepted_order)
    confirm_service(accepted_order.pk, accepted_order.provider)
    accepted_order.refresh_from_db()
    accepted_order.service_confirmation_requested_at = timezone.now() - timedelta(hours=73)
    accepted_order.save(update_fields=["service_confirmation_requested_at"])

    assert auto_confirm_due_services() == 1
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.PAYOUT_PENDING
    assert get_held_balance(accepted_order) == 13500
    assert (
        LedgerTransaction.objects.filter(
            order=accepted_order,
            kind=LedgerTransaction.Kind.RELEASE,
        ).count()
        == 1
    )

    payout = Payout.objects.get(order=accepted_order)
    record_mock_payout_result(
        payout_id=payout.pk,
        actor=accepted_order.provider,
        succeeded=False,
        error="Échec simulé.",
    )
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.PAYOUT_FAILED
    assert get_held_balance(accepted_order) == 13500

    record_mock_payout_result(
        payout_id=payout.pk,
        actor=accepted_order.provider,
        succeeded=True,
    )
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.PAYOUT_SENT
    assert get_held_balance(accepted_order) == 0
    assert (
        LedgerTransaction.objects.filter(
            order=accepted_order,
            kind=LedgerTransaction.Kind.PAYOUT,
        ).count()
        == 1
    )


def test_open_dispute_blocks_auto_confirmation_and_admin_can_refund(accepted_order):
    pay_order(accepted_order)
    dispute = Dispute.objects.create(
        order=accepted_order,
        opened_by=accepted_order.client,
        reason="La prestation n'est pas terminée.",
    )
    accepted_order.status = Order.Status.DISPUTED
    accepted_order.service_confirmation_requested_at = timezone.now() - timedelta(hours=73)
    accepted_order.save(update_fields=["status", "service_confirmation_requested_at"])

    assert auto_confirm_due_services() == 0
    dispute = resolve_dispute(
        dispute_id=dispute.pk,
        actor=accepted_order.client,
        resolution=Dispute.Resolution.REFUND,
        reason="Remboursement décidé en test.",
    )

    accepted_order.refresh_from_db()
    assert dispute.status == Dispute.Status.RESOLVED
    assert accepted_order.status == Order.Status.REFUNDED
    assert Refund.objects.get(order=accepted_order).amount_xof == 15000
    assert get_held_balance(accepted_order) == 0


def test_dispute_can_release_or_split_funds(accepted_order):
    pay_order(accepted_order)
    dispute = Dispute.objects.create(
        order=accepted_order,
        opened_by=accepted_order.provider,
        reason="Décision à prendre.",
    )
    accepted_order.status = Order.Status.DISPUTED
    accepted_order.save(update_fields=["status"])
    resolve_dispute(
        dispute_id=dispute.pk,
        actor=accepted_order.client,
        resolution=Dispute.Resolution.SPLIT,
        reason="Partage testé.",
        refund_xof=5000,
    )

    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.PARTIALLY_REFUNDED
    assert Refund.objects.get(order=accepted_order).amount_xof == 5000
    assert Payout.objects.get(order=accepted_order).amount_xof == 9000
    assert get_held_balance(accepted_order) == 9000


def test_cancellation_before_payment_and_provider_cancellation_after_payment(accepted_order):
    client = APIClient()
    client.force_authenticate(accepted_order.client)
    response = client.post(f"/api/orders/{accepted_order.pk}/cancel/")

    assert response.status_code == 200
    assert response.data["status"] == Order.Status.CANCELLED
    assert Refund.objects.count() == 0

    accepted_order.status = Order.Status.PAID_HELD
    accepted_order.save(update_fields=["status"])
    LedgerTransaction.objects.create(
        order=accepted_order,
        kind=LedgerTransaction.Kind.COLLECTION,
        idempotency_key=f"order:{accepted_order.pk}:collection",
        reason="Encaissement de test.",
    )
    LedgerEntry.objects.bulk_create(
        [
            LedgerEntry(
                transaction=accepted_order.ledger_transactions.get(),
                account=LedgerEntry.Account.CASH_CLEARING,
                side=LedgerEntry.Side.DEBIT,
                amount_xof=15000,
            ),
            LedgerEntry(
                transaction=accepted_order.ledger_transactions.get(),
                account=LedgerEntry.Account.ESCROW_PAYABLE,
                side=LedgerEntry.Side.CREDIT,
                amount_xof=15000,
            ),
        ]
    )
    provider_client = APIClient()
    provider_client.force_authenticate(accepted_order.provider)
    response = provider_client.post(f"/api/orders/{accepted_order.pk}/cancel/")

    assert response.status_code == 200
    assert response.data["status"] == Order.Status.REFUNDED
    assert Refund.objects.get(order=accepted_order).amount_xof == 15000
    assert get_held_balance(accepted_order) == 0


def test_client_cancellation_applies_configured_fee_and_release_cannot_repeat(accepted_order):
    pay_order(accepted_order)
    client = APIClient()
    client.force_authenticate(accepted_order.client)
    response = client.post(f"/api/orders/{accepted_order.pk}/cancel/")

    assert response.status_code == 200
    assert Refund.objects.get(order=accepted_order).amount_xof == 13500
    assert Refund.objects.get(order=accepted_order).fee_xof == 1500
    assert get_held_balance(accepted_order) == 0

    with pytest.raises(FinancialConflict):
        confirm_service(accepted_order.pk, accepted_order.client)


def test_review_is_available_after_payout_once_per_participant(accepted_order):
    client = APIClient()
    client.force_authenticate(accepted_order.client)
    review_url = f"/api/orders/{accepted_order.pk}/reviews/"
    early = client.post(review_url, {"rating": 5, "comment": "Très bien."}, format="json")
    assert early.status_code == 409

    pay_order(accepted_order)
    confirm_service(accepted_order.pk, accepted_order.client)
    payout = Payout.objects.get(order=accepted_order)
    record_mock_payout_result(
        payout_id=payout.pk,
        actor=accepted_order.provider,
        succeeded=True,
    )
    response = client.post(review_url, {"rating": 5, "comment": "Très bien."}, format="json")
    assert response.status_code == 201
    assert response.data["author_name"] == "Client"
    assert Review.objects.get(order=accepted_order).recipient == accepted_order.provider

    duplicate = client.post(review_url, {"rating": 4}, format="json")
    assert duplicate.status_code == 409


def test_user_can_export_own_data_and_privacy_request_is_recorded(accepted_order):
    client = APIClient()
    client.force_authenticate(accepted_order.client)

    response = client.get("/api/profile/export/")

    assert response.status_code == 200
    assert response.data["profile"]["phone_number"] == accepted_order.client.phone_number
    assert response.data["orders"][0]["id"] == str(accepted_order.pk)
    assert PrivacyRequest.objects.get(user=accepted_order.client).kind == PrivacyRequest.Kind.EXPORT


def test_deletion_anonymizes_profile_but_preserves_financial_records(accepted_order):
    from marketplace.models import Message, OneTimeCode

    old_phone = accepted_order.client.phone_number
    OneTimeCode.objects.create(
        phone_number=old_phone,
        code_hash="hashed-code",
        expires_at=timezone.now() + timedelta(minutes=5),
    )
    message = Message.objects.create(
        conversation=accepted_order.request.conversation,
        sender=accepted_order.client,
        body="Mon numéro personnel est 123.",
    )
    client = APIClient()
    client.force_authenticate(accepted_order.client)

    response = client.post("/api/profile/deletion/", {"confirm": True}, format="json")

    assert response.status_code == 200
    accepted_order.client.refresh_from_db()
    message.refresh_from_db()
    assert accepted_order.client.is_active is False
    assert accepted_order.client.phone_number != old_phone
    assert "123" not in message.body
    assert message.sender is None
    assert OneTimeCode.objects.count() == 0
    assert Order.objects.filter(pk=accepted_order.pk).exists()
    assert PrivacyRequest.objects.get(user=accepted_order.client).status == "completed"


def test_user_report_requires_a_related_user_or_request(accepted_order):
    client = APIClient()
    client.force_authenticate(accepted_order.client)
    missing_target = client.post("/api/reports/", {"reason": "Comportement abusif"})
    assert missing_target.status_code == 400

    valid = client.post(
        "/api/reports/",
        {
            "reported_user": accepted_order.provider.pk,
            "reason": "Comportement abusif",
            "details": "Propos inappropriés.",
        },
        format="json",
    )
    assert valid.status_code == 201
    assert valid.data["reported_user"] == accepted_order.provider.pk


@pytest.mark.parametrize(
    ("backend", "debug"),
    [("mock", False), ("real", True)],
)
def test_mock_payment_operations_require_debug_and_mock_backend(
    accepted_order, backend, debug
):
    with override_settings(PAYMENT_BACKEND=backend, DEBUG=debug):
        with pytest.raises(NotImplementedError):
            create_payment_attempt(accepted_order.pk)


def test_commission_rejects_invalid_configuration():
    with override_settings(PLATFORM_COMMISSION_PERCENT=100):
        with pytest.raises(ValueError):
            calculate_commission(1000)


def test_order_creation_rejects_inconsistent_proposal_state(accepted_order):
    accepted_order.request.status = ServiceRequest.Status.OPEN
    accepted_order.request.save(update_fields=["status"])

    with pytest.raises(FinancialConflict):
        create_order_for_accepted_proposal(accepted_order.proposal)


def test_order_creation_rejects_a_different_proposal_for_existing_order(accepted_order):
    other_proposal = Proposal.objects.create(
        request=accepted_order.request,
        provider=User.objects.create_user(phone_number="+22933333333", role=User.Role.PROVIDER),
        message="Autre proposition.",
        price_xof=20000,
        status=Proposal.Status.ACCEPTED,
    )

    with pytest.raises(FinancialConflict):
        create_order_for_accepted_proposal(other_proposal)


def test_payment_attempt_reuses_active_attempt_and_expires_old_attempt(accepted_order):
    first = create_payment_attempt(accepted_order.pk)
    reused = create_payment_attempt(accepted_order.pk)

    assert reused.pk == first.pk
    assert accepted_order.request.conversation.messages.filter(kind="payment_link").count() == 1

    first.expires_at = timezone.now() - timedelta(seconds=1)
    first.save(update_fields=["expires_at"])
    replacement = create_payment_attempt(accepted_order.pk)

    first.refresh_from_db()
    assert first.status == PaymentAttempt.Status.EXPIRED
    assert replacement.pk != first.pk


def test_payment_attempt_rejects_orders_not_waiting_for_payment(accepted_order):
    accepted_order.status = Order.Status.PAID_HELD
    accepted_order.save(update_fields=["status"])

    with pytest.raises(FinancialConflict):
        create_payment_attempt(accepted_order.pk)


def test_webhook_rejects_unknown_reference_and_expired_attempt(accepted_order):
    with pytest.raises(ValidationError):
        process_payment_webhook(
            event_id="unknown-reference",
            provider_reference="00000000-0000-0000-0000-000000000001",
            amount_xof=accepted_order.amount_xof,
            raw_body=b"unknown-reference",
        )

    attempt = create_attempt(accepted_order)
    attempt.expires_at = timezone.now() - timedelta(seconds=1)
    attempt.save(update_fields=["expires_at"])
    with pytest.raises(FinancialConflict):
        process_payment_webhook(
            event_id="expired-attempt",
            provider_reference=attempt.provider_reference,
            amount_xof=attempt.amount_xof,
            raw_body=b"expired-attempt",
        )


def test_successful_attempt_ignores_a_new_duplicate_event(accepted_order):
    attempt = pay_order(accepted_order)

    assert (
        process_payment_webhook(
            event_id="second-provider-event",
            provider_reference=attempt.provider_reference,
            amount_xof=attempt.amount_xof,
            raw_body=b"second-provider-event",
        )
        is False
    )
    assert accepted_order.ledger_transactions.count() == 1


def test_signature_verification_requires_a_matching_signature():
    payload = b'{"event_id":"event"}'
    signature = hmac.new(b"test-webhook-secret", payload, hashlib.sha256).hexdigest()

    with override_settings(PAYMENT_WEBHOOK_SECRET="test-webhook-secret"):
        assert verify_webhook_signature(payload, signature)
        assert not verify_webhook_signature(payload, "")
        assert not verify_webhook_signature(payload, "invalid")


@pytest.mark.parametrize(
    "entries",
    [
        [],
        [(LedgerEntry.Account.CASH_CLEARING, LedgerEntry.Side.DEBIT, 0)],
        [
            (LedgerEntry.Account.CASH_CLEARING, LedgerEntry.Side.DEBIT, 100),
            (LedgerEntry.Account.ESCROW_PAYABLE, LedgerEntry.Side.CREDIT, 99),
        ],
    ],
)
def test_ledger_rejects_empty_nonpositive_or_unbalanced_entries(accepted_order, entries):
    with pytest.raises(ValueError):
        _post_ledger(
            order=accepted_order,
            kind=LedgerTransaction.Kind.COLLECTION,
            idempotency_key="invalid-ledger-entry",
            reason="Écriture invalide.",
            entries=entries,
        )


def test_confirmation_rejects_unrelated_actor(accepted_order):
    pay_order(accepted_order)
    unrelated = User.objects.create_user(phone_number="+22944444444", role=User.Role.CLIENT)

    with pytest.raises(FinancialConflict):
        confirm_service(accepted_order.pk, unrelated)


def test_cancellation_rejects_unrelated_actor_and_invalid_fee(accepted_order):
    unrelated = User.objects.create_user(phone_number="+22955555555", role=User.Role.CLIENT)
    with pytest.raises(FinancialConflict):
        cancel_order(accepted_order.pk, unrelated)

    pay_order(accepted_order)
    with override_settings(CLIENT_CANCELLATION_FEE_PERCENT=100):
        with pytest.raises(ValueError):
            cancel_order(accepted_order.pk, accepted_order.client)


def test_cancellation_rejects_paid_out_orders(accepted_order):
    accepted_order.status = Order.Status.CANCELLED
    accepted_order.save(update_fields=["status"])

    with pytest.raises(FinancialConflict):
        cancel_order(accepted_order.pk, accepted_order.client)


def test_open_dispute_requires_an_involved_party_and_held_order(accepted_order):
    pay_order(accepted_order)
    unrelated = User.objects.create_user(phone_number="+22966666666", role=User.Role.CLIENT)
    with pytest.raises(FinancialConflict):
        open_dispute(accepted_order.pk, unrelated, "Demande non autorisée.")

    dispute = open_dispute(
        accepted_order.pk,
        accepted_order.client,
        "Désaccord sur la prestation.",
    )
    assert dispute.status == Dispute.Status.OPEN
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.DISPUTED

    other_request = ServiceRequest.objects.create(
        client=accepted_order.client,
        category=accepted_order.request.category,
        title="Demande indépendante",
        description="Demande de test.",
        public_area="Cotonou",
    )
    other_proposal = Proposal.objects.create(
        request=other_request,
        provider=accepted_order.provider,
        message="Proposition indépendante.",
        price_xof=1000,
        status=Proposal.Status.ACCEPTED,
    )
    other_order = Order.objects.create(
        request=other_request,
        proposal=other_proposal,
        client=accepted_order.client,
        provider=accepted_order.provider,
        amount_xof=1000,
        commission_xof=100,
    )
    with pytest.raises(FinancialConflict):
        open_dispute(other_order.pk, accepted_order.client, "Pas encore payée.")


def test_dispute_resolution_rejects_closed_dispute_and_invalid_decisions(accepted_order):
    pay_order(accepted_order)
    dispute = open_dispute(
        accepted_order.pk,
        accepted_order.client,
        "Désaccord sur la prestation.",
    )

    with pytest.raises(ValidationError):
        resolve_dispute(
            dispute_id=dispute.pk,
            actor=accepted_order.client,
            resolution=Dispute.Resolution.SPLIT,
            reason="Montant incorrect.",
            refund_xof=accepted_order.amount_xof,
        )

    with pytest.raises(ValidationError):
        resolve_dispute(
            dispute_id=dispute.pk,
            actor=accepted_order.client,
            resolution="unknown",
            reason="Décision inconnue.",
        )

    resolve_dispute(
        dispute_id=dispute.pk,
        actor=accepted_order.client,
        resolution=Dispute.Resolution.REFUND,
        reason="Remboursement.",
    )
    with pytest.raises(FinancialConflict):
        resolve_dispute(
            dispute_id=dispute.pk,
            actor=accepted_order.client,
            resolution=Dispute.Resolution.REFUND,
            reason="Décision déjà prise.",
        )


def test_dispute_release_resolution_creates_payout(accepted_order):
    pay_order(accepted_order)
    dispute = open_dispute(
        accepted_order.pk,
        accepted_order.provider,
        "Décision de libération.",
    )

    resolve_dispute(
        dispute_id=dispute.pk,
        actor=accepted_order.client,
        resolution=Dispute.Resolution.RELEASE,
        reason="Prestation validée.",
    )

    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.PAYOUT_PENDING
    assert Payout.objects.get(order=accepted_order).amount_xof == 13500


def test_payout_result_is_idempotent_after_success_and_rejects_invalid_state(accepted_order):
    pay_order(accepted_order)
    confirm_service(accepted_order.pk, accepted_order.client)
    payout = Payout.objects.get(order=accepted_order)
    first = record_mock_payout_result(
        payout_id=payout.pk,
        actor=accepted_order.provider,
        succeeded=True,
    )
    assert (
        record_mock_payout_result(
            payout_id=payout.pk,
            actor=accepted_order.provider,
            succeeded=False,
            error="Ne doit pas être repris.",
        ).pk
        == first.pk
    )

    payout.status = "processing"
    payout.save(update_fields=["status"])
    with pytest.raises(FinancialConflict):
        record_mock_payout_result(
            payout_id=payout.pk,
            actor=accepted_order.provider,
            succeeded=True,
        )
