import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.gis.geos import Point
from django.db import transaction
from django.db.models import IntegerField, Sum
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from . import notifications
from .models import (
    Dispute,
    FinancialAuditEvent,
    LedgerEntry,
    LedgerTransaction,
    Message,
    OpsAlert,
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


class ProviderCapExceeded(APIException):
    status_code = 409
    default_detail = (
        "Montant au-delà du plafond pour un nouveau prestataire. "
        "Le paiement par étapes n'est pas encore disponible."
    )
    default_code = "provider_cap_exceeded"


class StartCodeInvalid(APIException):
    status_code = 422
    default_code = "start_code_invalid"

    def __init__(self, attempts_left):
        super().__init__(
            detail=(
                f"Code incorrect. Il reste {attempts_left} essai{'s' if attempts_left > 1 else ''}."
            )
        )


class StartCodeLocked(APIException):
    status_code = 423
    default_detail = (
        "La saisie du code est bloquée après plusieurs erreurs. L'équipe ToutPrès a été prévenue."
    )
    default_code = "start_code_locked"


class StartCodeMissing(APIException):
    status_code = 409
    default_detail = "Le client n'a pas encore généré de code de démarrage."
    default_code = "start_code_missing"


def _require_mock_backend():
    if settings.PAYMENT_BACKEND != "mock" or not settings.DEBUG:
        raise NotImplementedError("Les opérations Mobile Money simulées sont réservées au debug.")


def calculate_commission(amount_xof):
    percent = settings.PLATFORM_COMMISSION_PERCENT
    if not 0 <= percent < 100:
        raise ValueError("PLATFORM_COMMISSION_PERCENT doit être compris entre 0 et 99.")
    return amount_xof * percent // 100


def _audit(action, *, order=None, actor=None, reason="", **metadata):
    """Journal d'audit : métadonnées sans données personnelles ni code."""
    FinancialAuditEvent.objects.create(
        order=order,
        actor=actor,
        action=action,
        reason=reason[:500],
        metadata=metadata,
    )


def record_security_event(action, **metadata):
    _audit(action, **metadata)


def _alert(kind, *, order=None, message):
    OpsAlert.objects.create(kind=kind, order=order, message=message[:300])


def settled_jobs_count(provider):
    return Payout.objects.filter(order__provider=provider, status=Payout.Status.SENT).count()


def is_new_provider(provider):
    return settled_jobs_count(provider) < settings.NEW_PROVIDER_MIN_SETTLED_JOBS


def create_order_for_accepted_proposal(proposal):
    service_request = ServiceRequest.objects.select_for_update().get(pk=proposal.request_id)
    if (
        service_request.status != ServiceRequest.Status.ACCEPTED
        or proposal.status != Proposal.Status.ACCEPTED
    ):
        raise FinancialConflict()
    existing = Order.objects.filter(request=service_request).first()
    if existing is None and proposal.price_xof > settings.NEW_PROVIDER_CAP_XOF:
        if is_new_provider(proposal.provider):
            raise ProviderCapExceeded()
    scheduled_for = service_request.preferred_date or (
        timezone.now() + timedelta(hours=settings.NO_SHOW_DEFAULT_DELAY_HOURS)
    )
    order, created = Order.objects.get_or_create(
        request=service_request,
        defaults={
            "proposal": proposal,
            "client": service_request.client,
            "provider": proposal.provider,
            "amount_xof": proposal.price_xof,
            "commission_xof": calculate_commission(proposal.price_xof),
            "scheduled_for": scheduled_for,
        },
    )
    if not created and (order.proposal_id != proposal.pk or order.amount_xof != proposal.price_xof):
        raise FinancialConflict()
    if created:
        _audit("order_created", order=order, amount_xof=order.amount_xof)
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
    notifications.notify(
        order.client,
        kind=notifications.Kind.PAYMENT_LINK,
        title="Lien de paiement disponible",
        body=(
            f"Payez {order.amount_xof} FCFA dans l'application ToutPrès pour lancer la prestation."
        ),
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

        _post_ledger(
            order=order,
            kind=LedgerTransaction.Kind.COLLECTION,
            idempotency_key=f"order:{order.pk}:collection",
            reason="Paiement Mobile Money simulé confirmé.",
            entries=[
                (LedgerEntry.Account.CASH_CLEARING, LedgerEntry.Side.DEBIT, amount_xof),
                (LedgerEntry.Account.ESCROW_PAYABLE, LedgerEntry.Side.CREDIT, amount_xof),
            ],
        )
        attempt.status = PaymentAttempt.Status.SUCCEEDED
        attempt.confirmed_at = timezone.now()
        attempt.save(update_fields=["status", "confirmed_at"])
        order.status = Order.Status.PAID_HELD
        order.paid_at = attempt.confirmed_at
        order.save(update_fields=["status", "paid_at", "updated_at"])
        _audit("payment_confirmed", order=order, amount_xof=amount_xof)
        Message.objects.create(
            conversation=order.request.conversation,
            body="Paiement sécurisé confirmé. Le client communiquera le code de démarrage.",
            kind=Message.Kind.SYSTEM,
        )
        notifications.notify(
            order.provider,
            kind=notifications.Kind.PROPOSAL_ACCEPTED,
            title="Paiement sécurisé",
            body="Le client a payé. Démarrez la prestation avec son code.",
        )
        notifications.notify(
            order.client,
            kind=notifications.Kind.PROPOSAL_ACCEPTED,
            title="Paiement sécurisé",
            body="Votre paiement est retenu. Affichez votre code au prestataire à son arrivée.",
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


def _approximate_point(latitude, longitude):
    """Position approximative (≈110 m) : jamais la position précise n'est conservée."""
    if latitude is None or longitude is None:
        return None
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValidationError({"latitude": "Position géographique invalide."})
    return Point(round(longitude, 3), round(latitude, 3), srid=4326)


def issue_start_code(*, order_id, actor):
    """Génère un code de démarrage à 4 chiffres, stocké haché, affiché une seule fois au client."""
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if actor.pk != order.client_id:
            raise FinancialConflict()
        if order.status not in (Order.Status.PAID_HELD, Order.Status.NO_SHOW_REVIEW):
            raise FinancialConflict()
        if order.start_code_locked_at:
            raise StartCodeLocked()
        code = f"{secrets.randbelow(10_000):04d}"
        order.start_code_hash = make_password(code)
        order.save(update_fields=["start_code_hash", "updated_at"])
        _audit("start_code_issued", order=order, actor=actor)
        return code


def start_order(*, order_id, actor, code, latitude=None, longitude=None):
    """Démarrage par le prestataire.

    Les erreurs sont levées hors du bloc atomique : sinon le rollback annulerait le
    compteur d'échecs et le blocage, ce qui permettrait des essais illimités.
    """
    now = timezone.now()
    error = None
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if actor.pk != order.provider_id:
            raise FinancialConflict()
        if order.status == Order.Status.STARTED:
            return order
        if order.status == Order.Status.NO_SHOW_REVIEW:
            if order.no_show_contested_at or (
                order.no_show_contest_deadline and order.no_show_contest_deadline <= now
            ):
                raise FinancialConflict()
        elif order.status != Order.Status.PAID_HELD:
            raise FinancialConflict()
        if order.start_code_locked_at:
            _audit("start_attempt_while_locked", order=order, actor=actor)
            error = StartCodeLocked()
        elif not order.start_code_hash:
            error = StartCodeMissing()
        elif not check_password(code, order.start_code_hash):
            order.start_code_failures += 1
            _audit(
                "start_code_failed",
                order=order,
                actor=actor,
                failures=order.start_code_failures,
            )
            if order.start_code_failures >= settings.START_CODE_MAX_FAILURES:
                order.start_code_locked_at = now
                _alert(
                    OpsAlert.Kind.START_CODE_LOCKED,
                    order=order,
                    message="Saisie du code de démarrage bloquée après 3 erreurs.",
                )
                error = StartCodeLocked()
            else:
                error = StartCodeInvalid(
                    settings.START_CODE_MAX_FAILURES - order.start_code_failures,
                )
            order.save(update_fields=["start_code_failures", "start_code_locked_at", "updated_at"])
        else:
            order.start_code_failures = 0
            order.started_at = now
            order.status = Order.Status.STARTED
            order.start_approx_location = _approximate_point(latitude, longitude)
            order.save(
                update_fields=[
                    "start_code_failures",
                    "started_at",
                    "status",
                    "start_approx_location",
                    "updated_at",
                ]
            )
            _audit("service_started", order=order, actor=actor)
            Message.objects.create(
                conversation=order.request.conversation,
                body="La prestation a démarré. Le client a 72 heures pour confirmer la fin.",
                kind=Message.Kind.SYSTEM,
            )
            notifications.notify(
                order.client,
                kind=notifications.Kind.SERVICE_STARTED,
                title="Prestation démarrée",
                body="Le prestataire a démarré la prestation.",
            )
            return order
    raise error


def flag_no_show_orders(now=None):
    """Passe en réexamen les commandes payées non démarrées à la date prévue."""
    now = now or timezone.now()
    due_ids = list(
        Order.objects.filter(status=Order.Status.PAID_HELD, scheduled_for__lte=now).values_list(
            "pk", flat=True
        )
    )
    flagged = 0
    for order_id in due_ids:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=order_id)
            if order.status != Order.Status.PAID_HELD or order.scheduled_for > now:
                continue
            order.status = Order.Status.NO_SHOW_REVIEW
            order.no_show_contest_deadline = now + timedelta(hours=settings.NO_SHOW_CONTEST_HOURS)
            order.save(update_fields=["status", "no_show_contest_deadline", "updated_at"])
            _audit("no_show_review_opened", order=order)
            for user in (order.client, order.provider):
                notifications.notify(
                    user,
                    kind=notifications.Kind.NO_SHOW_REVIEW,
                    title="Prestation non démarrée",
                    body="La prestation n'a pas démarré à la date prévue. Un réexamen est ouvert.",
                )
            flagged += 1
    return flagged


def contest_no_show(*, order_id, actor, reason):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        now = timezone.now()
        if actor.pk != order.provider_id:
            raise FinancialConflict()
        if (
            order.status != Order.Status.NO_SHOW_REVIEW
            or order.no_show_contest_deadline is None
            or order.no_show_contest_deadline <= now
            or order.no_show_contested_at is not None
        ):
            raise FinancialConflict()
        dispute = Dispute.objects.create(order=order, opened_by=actor, reason=reason)
        order.no_show_contested_at = now
        order.status = Order.Status.DISPUTED
        order.save(update_fields=["no_show_contested_at", "status", "updated_at"])
        _audit("no_show_contested", order=order, actor=actor, reason=reason)
        _alert(
            OpsAlert.Kind.NO_SHOW_CONTESTED,
            order=order,
            message="Le prestataire conteste le réexamen sans démarrage. Décision requise.",
        )
        return dispute


def process_no_show_refunds(now=None):
    """Rembourse automatiquement les commandes non démarrées et non contestées à l'échéance."""
    now = now or timezone.now()
    due_ids = list(
        Order.objects.filter(
            status=Order.Status.NO_SHOW_REVIEW,
            no_show_contest_deadline__lte=now,
            no_show_contested_at__isnull=True,
        ).values_list("pk", flat=True)
    )
    refunded = 0
    for order_id in due_ids:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=order_id)
            if (
                order.status != Order.Status.NO_SHOW_REVIEW
                or order.no_show_contested_at is not None
                or order.no_show_contest_deadline > now
            ):
                continue
            _refund_funds(
                order,
                refund_amount=order.amount_xof,
                fee=0,
                reason=Refund.Reason.NO_SHOW,
                actor=None,
                audit_reason="Remboursement automatique : prestation non démarrée.",
            )
            order.status = Order.Status.REFUNDED
            order.save(update_fields=["status", "updated_at"])
            notifications.notify(
                order.client,
                kind=notifications.Kind.NO_SHOW_REVIEW,
                title="Remboursement effectué",
                body="La prestation n'ayant pas démarré, votre paiement vous est remboursé.",
            )
            refunded += 1
    return refunded


def confirm_service(order_id, actor):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if actor.pk != order.client_id:
            raise FinancialConflict()
        if order.status != Order.Status.STARTED:
            raise FinancialConflict()
        order.service_confirmed_at = timezone.now()
        _audit("service_confirmed_by_client", order=order, actor=actor)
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
    _audit("funds_released", order=order, actor=actor, payout_xof=payout_amount)
    return order


def auto_confirm_due_services(now=None):
    """Libère les commandes démarrées dont le délai de confirmation est échu, sans litige."""
    now = now or timezone.now()
    cutoff = now - timedelta(hours=settings.AUTO_CONFIRMATION_HOURS)
    due_order_ids = list(
        Order.objects.filter(
            status=Order.Status.STARTED,
            started_at__lte=cutoff,
        )
        .exclude(dispute__status=Dispute.Status.OPEN)
        .values_list("pk", flat=True)
    )
    confirmed = 0
    for order_id in due_order_ids:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=order_id)
            if (
                order.status == Order.Status.STARTED
                and order.started_at
                and order.started_at <= cutoff
                and not Dispute.objects.filter(order=order, status=Dispute.Status.OPEN).exists()
            ):
                order.service_confirmed_at = now
                _audit("auto_confirmed_after_start", order=order)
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
            _audit("cancelled_before_payment", order=order, actor=actor)
            return order
        if order.status not in (Order.Status.PAID_HELD, Order.Status.NO_SHOW_REVIEW):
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
        if order.status not in (Order.Status.PAID_HELD, Order.Status.STARTED):
            raise FinancialConflict()
        dispute = Dispute.objects.create(order=order, opened_by=actor, reason=reason)
        order.status = Order.Status.DISPUTED
        order.save(update_fields=["status", "updated_at"])
        _audit("dispute_opened", order=order, actor=actor)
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
        _audit("dispute_resolved", order=order, actor=actor, reason=reason, resolution=resolution)
        return dispute


def unlock_start_code(*, order_id, actor, reason):
    """Déblocage par le back-office, journalisé avec motif."""
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if not order.start_code_locked_at:
            raise FinancialConflict()
        order.start_code_locked_at = None
        order.start_code_failures = 0
        order.save(update_fields=["start_code_locked_at", "start_code_failures", "updated_at"])
        _audit("start_code_unlocked", order=order, actor=actor, reason=reason)
        return order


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
    _audit("refund_posted", order=order, actor=actor, reason=audit_reason, amount_xof=refund_amount)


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
            _alert(
                OpsAlert.Kind.PAYOUT_FAILED,
                order=order,
                message="Reversement en échec : les fonds restent retenus.",
            )
        order.save(update_fields=["status", "updated_at"])
        _audit(
            "payout_result",
            order=order,
            actor=actor,
            succeeded=succeeded,
            attempts=payout.attempts,
        )
        return payout
