import hashlib
import hmac
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import IntegerField, Sum
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from .models import (
    Dispute,
    LedgerEntry,
    LedgerTransaction,
    Message,
    Order,
    PaymentAttempt,
    PaymentWebhookEvent,
    Payout,
    Proposal,
    Refund,
    ServiceRequest,
)


class FinancialConflict(APIException):
    status_code = 409
    default_detail = "Cette opération financière n'est pas permise dans l'état actuel."
    default_code = "financial_conflict"


def _require_mock_backend():
    if settings.PAYMENT_BACKEND != "mock" or not settings.DEBUG:
        raise NotImplementedError("Les opérations Mobile Money simulées sont réservées au debug.")


def calculate_commission(amount_xof):
    percent = settings.PLATFORM_COMMISSION_PERCENT
    if not 0 <= percent < 100:
        raise ValueError("PLATFORM_COMMISSION_PERCENT doit être compris entre 0 et 99.")
    return amount_xof * percent // 100


def create_order_for_accepted_proposal(proposal):
    service_request = ServiceRequest.objects.select_for_update().get(pk=proposal.request_id)
    if (
        service_request.status != ServiceRequest.Status.ACCEPTED
        or proposal.status != Proposal.Status.ACCEPTED
    ):
        raise FinancialConflict()
    order, created = Order.objects.get_or_create(
        request=service_request,
        defaults={
            "proposal": proposal,
            "client": service_request.client,
            "provider": proposal.provider,
            "amount_xof": proposal.price_xof,
            "commission_xof": calculate_commission(proposal.price_xof),
        },
    )
    if not created and (order.proposal_id != proposal.pk or order.amount_xof != proposal.price_xof):
        raise FinancialConflict()
    return order


def create_payment_attempt(order_id):
    _require_mock_backend()
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.status != Order.Status.AWAITING_PAYMENT:
            raise FinancialConflict()
        now = timezone.now()
        active_attempt = order.payment_attempts.filter(
            status=PaymentAttempt.Status.PENDING,
            expires_at__gt=now,
        ).first()
        if active_attempt:
            _create_payment_link_message(order, active_attempt)
            return active_attempt
        order.payment_attempts.filter(status=PaymentAttempt.Status.PENDING).update(
            status=PaymentAttempt.Status.EXPIRED
        )
        attempt = PaymentAttempt.objects.create(
            order=order,
            amount_xof=order.amount_xof,
            expires_at=now + timedelta(minutes=settings.PAYMENT_LINK_EXPIRY_MINUTES),
        )
        _create_payment_link_message(order, attempt)
        return attempt


def _create_payment_link_message(order, attempt):
    conversation = order.request.conversation
    payment_attempt_id = str(attempt.pk)
    if conversation.messages.filter(
        kind=Message.Kind.PAYMENT_LINK,
        metadata__payment_attempt_id=payment_attempt_id,
    ).exists():
        return
    checkout_url = f"mock://payment/{attempt.checkout_token}"
    Message.objects.create(
        conversation=conversation,
        body=f"Commande de {order.amount_xof} FCFA prête. Le paiement simulé est disponible.",
        kind=Message.Kind.PAYMENT_LINK,
        metadata={
            "payment_attempt_id": payment_attempt_id,
            "checkout_url": checkout_url,
            "expires_at": attempt.expires_at.isoformat(),
        },
    )


def verify_webhook_signature(raw_body, signature):
    expected = hmac.new(
        settings.PAYMENT_WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return bool(signature) and hmac.compare_digest(expected, signature)


def process_payment_webhook(*, event_id, provider_reference, amount_xof, raw_body):
    _require_mock_backend()
    payload_hash = hashlib.sha256(raw_body).hexdigest()
    with transaction.atomic():
        event, created = PaymentWebhookEvent.objects.get_or_create(
            provider_event_id=event_id,
            defaults={"payload_sha256": payload_hash},
        )
        if not created:
            if event.payload_sha256 != payload_hash:
                raise ValidationError(
                    {"event_id": "Cet identifiant d'événement a déjà été utilisé."}
                )
            return False
        try:
            attempt = PaymentAttempt.objects.select_for_update().get(
                provider_reference=provider_reference,
            )
        except PaymentAttempt.DoesNotExist as exc:
            raise ValidationError(
                {"provider_reference": "Référence de paiement inconnue."}
            ) from exc

        if attempt.amount_xof != amount_xof:
            raise ValidationError({"amount_xof": "Le montant ne correspond pas à la commande."})
        if attempt.status == PaymentAttempt.Status.SUCCEEDED:
            return False
        order = Order.objects.select_for_update().get(pk=attempt.order_id)
        if (
            attempt.status != PaymentAttempt.Status.PENDING
            or attempt.expires_at <= timezone.now()
            or order.status != Order.Status.AWAITING_PAYMENT
        ):
            raise FinancialConflict()

        ledger = _post_ledger(
            order=order,
            kind=LedgerTransaction.Kind.COLLECTION,
            idempotency_key=f"order:{order.pk}:collection",
            reason="Paiement Mobile Money simulé confirmé.",
            entries=[
                (LedgerEntry.Account.CASH_CLEARING, LedgerEntry.Side.DEBIT, amount_xof),
                (LedgerEntry.Account.ESCROW_PAYABLE, LedgerEntry.Side.CREDIT, amount_xof),
            ],
        )
        del ledger
        attempt.status = PaymentAttempt.Status.SUCCEEDED
        attempt.confirmed_at = timezone.now()
        attempt.save(update_fields=["status", "confirmed_at"])
        order.status = Order.Status.PAID_HELD
        order.paid_at = attempt.confirmed_at
        order.save(update_fields=["status", "paid_at", "updated_at"])
        Message.objects.create(
            conversation=order.request.conversation,
            body="Paiement sécurisé confirmé. La prestation peut commencer.",
            kind=Message.Kind.SYSTEM,
        )
        return True


def _post_ledger(*, order, kind, idempotency_key, reason, entries, actor=None):
    debits = sum(amount for _, side, amount in entries if side == LedgerEntry.Side.DEBIT)
    credits = sum(amount for _, side, amount in entries if side == LedgerEntry.Side.CREDIT)
    if not entries or any(amount <= 0 for _, _, amount in entries) or debits != credits:
        raise ValueError(
            "Écriture comptable invalide : les débits et crédits doivent être équilibrés."
        )
    ledger, created = LedgerTransaction.objects.get_or_create(
        idempotency_key=idempotency_key,
        defaults={
            "order": order,
            "kind": kind,
            "reason": reason,
            "actor": actor,
        },
    )
    if created:
        LedgerEntry.objects.bulk_create(
            [
                LedgerEntry(
                    transaction=ledger,
                    account=account,
                    side=side,
                    amount_xof=amount,
                )
                for account, side, amount in entries
            ]
        )
    return ledger


def get_held_balance(order):
    totals = order.ledger_transactions.values("entries__side", "entries__account").annotate(
        amount=Sum(
            "entries__amount_xof",
            output_field=IntegerField(),
        )
    )
    credit = sum(
        row["amount"] or 0
        for row in totals
        if row["entries__account"]
        in (
            LedgerEntry.Account.ESCROW_PAYABLE,
            LedgerEntry.Account.PROVIDER_PAYABLE,
        )
        and row["entries__side"] == LedgerEntry.Side.CREDIT
    )
    debit = sum(
        row["amount"] or 0
        for row in totals
        if row["entries__account"]
        in (
            LedgerEntry.Account.ESCROW_PAYABLE,
            LedgerEntry.Account.PROVIDER_PAYABLE,
        )
        and row["entries__side"] == LedgerEntry.Side.DEBIT
    )
    return credit - debit


def confirm_service(order_id, actor):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.status != Order.Status.PAID_HELD:
            raise FinancialConflict()
        if actor.pk == order.provider_id:
            if order.service_confirmation_requested_at is None:
                order.service_confirmation_requested_at = timezone.now()
                order.save(update_fields=["service_confirmation_requested_at", "updated_at"])
            return order, False
        if actor.pk != order.client_id:
            raise FinancialConflict()
        order.service_confirmed_at = timezone.now()
        return _release_funds(order, actor=actor), True


def _release_funds(order, *, actor=None, service_value_xof=None):
    amount = order.amount_xof if service_value_xof is None else service_value_xof
    refund_amount = order.amount_xof - amount
    commission = calculate_commission(amount)
    payout_amount = amount - commission
    entries = [
        (LedgerEntry.Account.ESCROW_PAYABLE, LedgerEntry.Side.DEBIT, order.amount_xof),
    ]
    if refund_amount:
        entries.append((LedgerEntry.Account.CASH_CLEARING, LedgerEntry.Side.CREDIT, refund_amount))
    if commission:
        entries.append((LedgerEntry.Account.PLATFORM_REVENUE, LedgerEntry.Side.CREDIT, commission))
    if payout_amount:
        entries.append(
            (LedgerEntry.Account.PROVIDER_PAYABLE, LedgerEntry.Side.CREDIT, payout_amount)
        )
    _post_ledger(
        order=order,
        kind=LedgerTransaction.Kind.RELEASE,
        idempotency_key=f"order:{order.pk}:release",
        reason="Libération des fonds après confirmation de la prestation.",
        entries=entries,
        actor=actor,
    )
    if refund_amount:
        Refund.objects.create(
            order=order,
            amount_xof=refund_amount,
            reason=Refund.Reason.DISPUTE_RESOLUTION,
            idempotency_key=f"order:{order.pk}:refund",
        )
    if payout_amount:
        Payout.objects.create(order=order, amount_xof=payout_amount)
    order.status = Order.Status.PARTIALLY_REFUNDED if refund_amount else Order.Status.PAYOUT_PENDING
    order.service_confirmed_at = order.service_confirmed_at or timezone.now()
    order.save(update_fields=["status", "service_confirmed_at", "updated_at"])
    return order


def auto_confirm_due_services(now=None):
    now = now or timezone.now()
    cutoff = now - timedelta(hours=settings.AUTO_CONFIRMATION_HOURS)
    due_order_ids = list(
        Order.objects.filter(
            status=Order.Status.PAID_HELD,
            service_confirmation_requested_at__lte=cutoff,
        )
        .exclude(dispute__status=Dispute.Status.OPEN)
        .values_list("pk", flat=True)
    )
    confirmed = 0
    for order_id in due_order_ids:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=order_id)
            if (
                order.status == Order.Status.PAID_HELD
                and order.service_confirmation_requested_at
                and order.service_confirmation_requested_at <= cutoff
                and not Dispute.objects.filter(order=order, status=Dispute.Status.OPEN).exists()
            ):
                order.service_confirmed_at = now
                _release_funds(order)
                confirmed += 1
    return confirmed


def cancel_order(order_id, actor):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if actor.pk not in (order.client_id, order.provider_id):
            raise FinancialConflict()
        if order.status == Order.Status.AWAITING_PAYMENT:
            order.status = Order.Status.CANCELLED
            order.save(update_fields=["status", "updated_at"])
            ServiceRequest.objects.filter(pk=order.request_id).update(
                status=ServiceRequest.Status.CANCELLED
            )
            return order
        if order.status != Order.Status.PAID_HELD:
            raise FinancialConflict()
        fee_percent = settings.CLIENT_CANCELLATION_FEE_PERCENT
        if not 0 <= fee_percent < 100:
            raise ValueError("CLIENT_CANCELLATION_FEE_PERCENT doit être compris entre 0 et 99.")
        fee = order.amount_xof * fee_percent // 100 if actor.pk == order.client_id else 0
        refund_amount = order.amount_xof - fee
        _refund_funds(
            order,
            refund_amount=refund_amount,
            fee=fee,
            reason=(
                Refund.Reason.CLIENT_CANCELLATION
                if actor.pk == order.client_id
                else Refund.Reason.PROVIDER_CANCELLATION
            ),
            actor=actor,
            audit_reason="Remboursement après annulation.",
        )
        order.status = Order.Status.REFUNDED
        order.save(update_fields=["status", "updated_at"])
        ServiceRequest.objects.filter(pk=order.request_id).update(
            status=ServiceRequest.Status.CANCELLED
        )
        return order


def open_dispute(order_id, actor, reason):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if actor.pk not in (order.client_id, order.provider_id):
            raise FinancialConflict()
        if order.status != Order.Status.PAID_HELD:
            raise FinancialConflict()
        dispute = Dispute.objects.create(order=order, opened_by=actor, reason=reason)
        order.status = Order.Status.DISPUTED
        order.save(update_fields=["status", "updated_at"])
        return dispute


def resolve_dispute(*, dispute_id, actor, resolution, reason, refund_xof=None):
    with transaction.atomic():
        dispute = Dispute.objects.select_for_update().select_related("order").get(pk=dispute_id)
        order = Order.objects.select_for_update().get(pk=dispute.order_id)
        if dispute.status != Dispute.Status.OPEN or order.status != Order.Status.DISPUTED:
            raise FinancialConflict()
        if resolution == Dispute.Resolution.RELEASE:
            order.service_confirmed_at = timezone.now()
            _release_funds(order, actor=actor)
        elif resolution == Dispute.Resolution.REFUND:
            _refund_funds(
                order,
                refund_amount=order.amount_xof,
                fee=0,
                reason=Refund.Reason.DISPUTE_RESOLUTION,
                actor=actor,
                audit_reason="Remboursement intégral décidé après litige.",
            )
            order.status = Order.Status.REFUNDED
            order.save(update_fields=["status", "updated_at"])
        elif resolution == Dispute.Resolution.SPLIT:
            if refund_xof is None or not 0 < refund_xof < order.amount_xof:
                raise ValidationError(
                    {
                        "refund_xof": (
                            "Le remboursement partiel doit être compris entre 1 et le montant."
                        )
                    }
                )
            _release_funds(
                order,
                actor=actor,
                service_value_xof=order.amount_xof - refund_xof,
            )
        else:
            raise ValidationError({"resolution": "Décision de litige inconnue."})

        dispute.status = Dispute.Status.RESOLVED
        dispute.resolution = resolution
        dispute.refund_xof = refund_xof
        dispute.resolution_reason = reason
        dispute.resolved_by = actor
        dispute.resolved_at = timezone.now()
        dispute.save(
            update_fields=[
                "status",
                "resolution",
                "refund_xof",
                "resolution_reason",
                "resolved_by",
                "resolved_at",
            ]
        )
        return dispute


def _refund_funds(order, *, refund_amount, fee, reason, actor, audit_reason):
    entries = [
        (LedgerEntry.Account.ESCROW_PAYABLE, LedgerEntry.Side.DEBIT, order.amount_xof),
        (LedgerEntry.Account.CASH_CLEARING, LedgerEntry.Side.CREDIT, refund_amount),
    ]
    if fee:
        entries.append((LedgerEntry.Account.PLATFORM_REVENUE, LedgerEntry.Side.CREDIT, fee))
    _post_ledger(
        order=order,
        kind=LedgerTransaction.Kind.REFUND,
        idempotency_key=f"order:{order.pk}:refund",
        reason=audit_reason,
        entries=entries,
        actor=actor,
    )
    Refund.objects.create(
        order=order,
        amount_xof=refund_amount,
        fee_xof=fee,
        reason=reason,
        idempotency_key=f"order:{order.pk}:refund",
    )


def record_mock_payout_result(*, payout_id, actor, succeeded, error=""):
    _require_mock_backend()
    with transaction.atomic():
        payout = Payout.objects.select_for_update().select_related("order").get(pk=payout_id)
        order = Order.objects.select_for_update().get(pk=payout.order_id)
        if payout.status == Payout.Status.SENT:
            return payout
        if payout.status not in (Payout.Status.PENDING, Payout.Status.FAILED):
            raise FinancialConflict()
        payout.attempts += 1
        payout.last_error = "" if succeeded else error[:240]
        payout.status = Payout.Status.SENT if succeeded else Payout.Status.FAILED
        payout.save(update_fields=["attempts", "last_error", "status", "updated_at"])
        if succeeded:
            _post_ledger(
                order=order,
                kind=LedgerTransaction.Kind.PAYOUT,
                idempotency_key=f"order:{order.pk}:payout",
                reason="Reversement simulé au prestataire.",
                entries=[
                    (
                        LedgerEntry.Account.PROVIDER_PAYABLE,
                        LedgerEntry.Side.DEBIT,
                        payout.amount_xof,
                    ),
                    (LedgerEntry.Account.CASH_CLEARING, LedgerEntry.Side.CREDIT, payout.amount_xof),
                ],
                actor=actor,
            )
            order.status = Order.Status.PAYOUT_SENT
        else:
            order.status = Order.Status.PAYOUT_FAILED
        order.save(update_fields=["status", "updated_at"])
        return payout
