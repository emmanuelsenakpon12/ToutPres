from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from marketplace import notifications
from marketplace.finance import (
    FinancialConflict,
    ProviderCapExceeded,
    StartCodeInvalid,
    StartCodeLocked,
    StartCodeMissing,
    auto_confirm_due_services,
    confirm_service,
    contest_no_show,
    create_order_for_accepted_proposal,
    flag_no_show_orders,
    get_held_balance,
    issue_start_code,
    process_no_show_refunds,
    start_order,
    unlock_start_code,
)
from marketplace.models import (
    Conversation,
    Dispute,
    FinancialAuditEvent,
    NotificationEvent,
    OpsAlert,
    Order,
    Payout,
    Proposal,
    Refund,
    ServiceRequest,
)
from marketplace.payment_adapters import (
    ProviderNotConfigured,
    UnknownOperator,
    adapter_for_operator,
    operator_for_phone,
)
from marketplace.tests.test_finance import pay_order

pytestmark = pytest.mark.django_db


def wrong_code_for(code):
    return "0000" if code != "0000" else "1111"


def test_start_code_is_hashed_and_issued_only_to_the_client(accepted_order):
    pay_order(accepted_order)
    with pytest.raises(FinancialConflict):
        issue_start_code(order_id=accepted_order.pk, actor=accepted_order.provider)

    code = issue_start_code(order_id=accepted_order.pk, actor=accepted_order.client)
    accepted_order.refresh_from_db()
    assert len(code) == 4 and code.isdigit()
    assert code not in accepted_order.start_code_hash
    assert accepted_order.start_code_hash.startswith("pbkdf2_")
    assert FinancialAuditEvent.objects.filter(action="start_code_issued").exists()


def test_correct_start_code_moves_order_to_started_with_approximate_location(accepted_order):
    pay_order(accepted_order)
    code = issue_start_code(order_id=accepted_order.pk, actor=accepted_order.client)

    order = start_order(
        order_id=accepted_order.pk,
        actor=accepted_order.provider,
        code=code,
        latitude=6.3654321,
        longitude=2.4183456,
    )

    assert order.status == Order.Status.STARTED
    assert order.started_at is not None
    assert order.start_code_failures == 0
    # Position arrondie à 3 décimales (environ 110 m) : la position précise n'est jamais gardée.
    assert round(order.start_approx_location.x, 3) == 2.418
    assert round(order.start_approx_location.y, 3) == 6.365


def test_third_wrong_code_locks_entry_and_alerts_back_office(accepted_order):
    pay_order(accepted_order)
    code = issue_start_code(order_id=accepted_order.pk, actor=accepted_order.client)
    wrong = wrong_code_for(code)

    with pytest.raises(StartCodeInvalid) as first:
        start_order(order_id=accepted_order.pk, actor=accepted_order.provider, code=wrong)
    assert "2 essais" in str(first.value.detail)
    with pytest.raises(StartCodeInvalid):
        start_order(order_id=accepted_order.pk, actor=accepted_order.provider, code=wrong)
    with pytest.raises(StartCodeLocked):
        start_order(order_id=accepted_order.pk, actor=accepted_order.provider, code=wrong)

    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.PAID_HELD
    assert accepted_order.start_code_locked_at is not None
    assert OpsAlert.objects.filter(kind=OpsAlert.Kind.START_CODE_LOCKED).count() == 1

    # Même le bon code est refusé tant que le back-office n'a pas débloqué la saisie.
    with pytest.raises(StartCodeLocked):
        start_order(order_id=accepted_order.pk, actor=accepted_order.provider, code=code)


def test_back_office_unlock_is_audited_and_restores_start(accepted_order):
    pay_order(accepted_order)
    code = issue_start_code(order_id=accepted_order.pk, actor=accepted_order.client)
    wrong = wrong_code_for(code)
    for _ in range(2):
        with pytest.raises(StartCodeInvalid):
            start_order(order_id=accepted_order.pk, actor=accepted_order.provider, code=wrong)
    with pytest.raises(StartCodeLocked):
        start_order(order_id=accepted_order.pk, actor=accepted_order.provider, code=wrong)

    unlock_start_code(
        order_id=accepted_order.pk,
        actor=accepted_order.client,
        reason="Vérification téléphonique faite.",
    )
    order = start_order(order_id=accepted_order.pk, actor=accepted_order.provider, code=code)
    assert order.status == Order.Status.STARTED
    assert FinancialAuditEvent.objects.filter(action="start_code_unlocked").exists()


def test_start_requires_the_provider_and_an_issued_code(accepted_order):
    pay_order(accepted_order)
    with pytest.raises(StartCodeMissing):
        start_order(order_id=accepted_order.pk, actor=accepted_order.provider, code="1234")
    with pytest.raises(FinancialConflict):
        start_order(order_id=accepted_order.pk, actor=accepted_order.client, code="1234")


def test_no_show_is_flagged_then_refunded_automatically(accepted_order):
    pay_order(accepted_order)
    accepted_order.scheduled_for = timezone.now() - timedelta(minutes=1)
    accepted_order.save(update_fields=["scheduled_for"])

    assert flag_no_show_orders() == 1
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.NO_SHOW_REVIEW
    assert process_no_show_refunds() == 0  # délai de contestation non échu

    later = accepted_order.no_show_contest_deadline + timedelta(seconds=1)
    assert process_no_show_refunds(now=later) == 1
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.REFUNDED
    refund = Refund.objects.get(order=accepted_order)
    assert refund.amount_xof == 15000
    assert refund.reason == Refund.Reason.NO_SHOW
    assert get_held_balance(accepted_order) == 0
    assert process_no_show_refunds(now=later) == 0


def test_provider_contest_within_24_hours_opens_a_dispute_instead_of_refund(accepted_order):
    pay_order(accepted_order)
    accepted_order.scheduled_for = timezone.now() - timedelta(minutes=1)
    accepted_order.save(update_fields=["scheduled_for"])
    flag_no_show_orders()
    accepted_order.refresh_from_db()

    with pytest.raises(FinancialConflict):
        contest_no_show(
            order_id=accepted_order.pk,
            actor=accepted_order.client,
            reason="Le client conteste.",
        )
    contest_no_show(
        order_id=accepted_order.pk,
        actor=accepted_order.provider,
        reason="Je suis arrivé à l'heure.",
    )
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.DISPUTED
    assert Dispute.objects.filter(order=accepted_order).exists()
    assert OpsAlert.objects.filter(kind=OpsAlert.Kind.NO_SHOW_CONTESTED).exists()

    later = accepted_order.no_show_contest_deadline + timedelta(hours=1)
    assert process_no_show_refunds(now=later) == 0
    assert not Refund.objects.filter(order=accepted_order).exists()


def test_provider_can_still_start_during_review_window_when_not_contested(accepted_order):
    pay_order(accepted_order)
    accepted_order.scheduled_for = timezone.now() - timedelta(minutes=1)
    accepted_order.save(update_fields=["scheduled_for"])
    flag_no_show_orders()
    code = issue_start_code(order_id=accepted_order.pk, actor=accepted_order.client)

    order = start_order(order_id=accepted_order.pk, actor=accepted_order.provider, code=code)
    assert order.status == Order.Status.STARTED
    later = timezone.now() + timedelta(days=3)
    assert process_no_show_refunds(now=later) == 0


def test_auto_confirmation_needs_started_status_and_72_hours_after_start(accepted_order):
    pay_order(accepted_order)
    # Le prestataire ne peut pas déclencher la libération.
    with pytest.raises(FinancialConflict):
        confirm_service(accepted_order.pk, accepted_order.provider)

    # Commande payée mais jamais démarrée : jamais libérée automatiquement.
    accepted_order.started_at = timezone.now() - timedelta(days=10)
    accepted_order.save(update_fields=["started_at"])
    assert auto_confirm_due_services() == 0

    accepted_order.status = Order.Status.STARTED
    accepted_order.started_at = timezone.now() - timedelta(hours=71)
    accepted_order.save(update_fields=["status", "started_at"])
    assert auto_confirm_due_services() == 0

    accepted_order.started_at = timezone.now() - timedelta(hours=73)
    accepted_order.save(update_fields=["started_at"])
    assert auto_confirm_due_services() == 1
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.PAYOUT_PENDING


def test_scheduled_command_runs_the_time_based_jobs(accepted_order, capsys):
    pay_order(accepted_order)
    accepted_order.scheduled_for = timezone.now() - timedelta(minutes=1)
    accepted_order.save(update_fields=["scheduled_for"])
    call_command("run_scheduled_jobs")
    accepted_order.refresh_from_db()
    assert accepted_order.status == Order.Status.NO_SHOW_REVIEW
    assert "réexamen" in capsys.readouterr().out.lower()


def test_new_provider_cap_blocks_large_order_until_three_settled_jobs(accepted_order):
    service_request = accepted_order.request
    proposal = accepted_order.proposal
    proposal.price_xof = 30000
    proposal.save(update_fields=["price_xof"])
    accepted_order.delete()

    with pytest.raises(ProviderCapExceeded):
        create_order_for_accepted_proposal(proposal)

    for index in range(3):
        past_request = ServiceRequest.objects.create(
            client=service_request.client,
            category=service_request.category,
            title=f"Ancienne demande {index}",
            description="Historique.",
            public_area="Cotonou",
            status=ServiceRequest.Status.COMPLETED,
        )
        past_proposal = Proposal.objects.create(
            request=past_request,
            provider=proposal.provider,
            message="Historique",
            price_xof=5000,
            status=Proposal.Status.ACCEPTED,
        )
        past_order = Order.objects.create(
            request=past_request,
            proposal=past_proposal,
            client=service_request.client,
            provider=proposal.provider,
            amount_xof=5000,
            commission_xof=500,
        )
        Payout.objects.create(order=past_order, amount_xof=4500, status=Payout.Status.SENT)

    order = create_order_for_accepted_proposal(proposal)
    assert order.amount_xof == 30000


def test_notification_falls_back_to_sms_when_push_is_not_delivered(accepted_order, settings):
    settings.PUSH_BACKEND = "disabled"
    event = notifications.notify(
        accepted_order.client,
        kind=notifications.Kind.PAYMENT_LINK,
        title="Lien",
        body="Payez 15000 FCFA.",
    )
    event.refresh_from_db()
    assert event.push_delivered_at is None
    assert event.sms_due_at is not None

    assert notifications.dispatch_sms_fallbacks(now=event.sms_due_at - timedelta(seconds=1)) == 0
    assert notifications.dispatch_sms_fallbacks(now=event.sms_due_at) == 1
    event.refresh_from_db()
    assert event.sms_sent_at is not None


def test_push_delivery_prevents_sms_fallback(accepted_order, settings):
    settings.DEBUG = True
    settings.PUSH_BACKEND = "mock"
    notifications.MockPushAdapter.sent = []
    notifications.MockPushAdapter.deliver = True
    event = notifications.notify(
        accepted_order.client,
        kind=notifications.Kind.MESSAGE_RECEIVED,
        title="Message",
        body="Nouveau message.",
    )
    assert event.push_delivered_at is not None
    assert event.sms_due_at is None
    assert notifications.MockPushAdapter.sent == [(accepted_order.client.pk, "Message")]


def test_message_notifies_recipient_only_when_not_on_active_screen(accepted_order):
    client = APIClient()
    client.force_authenticate(accepted_order.provider)
    conversation = Conversation.objects.get(request=accepted_order.request)
    url = f"/api/conversations/{conversation.pk}/messages/"

    response = client.post(url, {"body": "Bonjour, je suis en route."}, format="json")
    assert response.status_code == 201
    assert NotificationEvent.objects.filter(
        recipient=accepted_order.client,
        kind=notifications.Kind.MESSAGE_RECEIVED,
    ).exists()

    seen = APIClient()
    seen.force_authenticate(accepted_order.client)
    assert seen.post(f"/api/conversations/{conversation.pk}/seen/").status_code == 204
    before = NotificationEvent.objects.count()
    client.post(url, {"body": "Deuxième message."}, format="json")
    assert NotificationEvent.objects.count() == before


def test_payment_adapter_never_calls_out_without_credentials():
    adapter = adapter_for_operator("mtn", env={})
    assert adapter.is_configured() is False
    with pytest.raises(ProviderNotConfigured):
        adapter.create_collection(reference="r", amount_xof=1000, phone_number="+22961000000")


def test_payment_adapter_with_credentials_still_does_not_call_out_in_this_release():
    env = {
        "MOOV_MONEY_BASE_URL": "https://sandbox.example.invalid",
        "MOOV_MONEY_API_USER": "user",
        "MOOV_MONEY_API_KEY": "key",
        "MOOV_MONEY_ENVIRONMENT": "sandbox",
    }
    adapter = adapter_for_operator("moov", env=env)
    assert adapter.is_configured() is True
    with pytest.raises(NotImplementedError):
        adapter.create_payout(reference="r", amount_xof=1000, phone_number="+22961000000")


def test_unknown_operator_prefix_blocks_payout_routing():
    with pytest.raises(UnknownOperator):
        operator_for_phone("+22961000000")
