"""Notifications : enregistrées avant envoi, push puis repli SMS.

Les adaptateurs push et SMS sont derrière des interfaces. Les seuls adaptateurs
disponibles sont des adaptateurs console ou mock : aucun appel réel n'est effectué.
"""

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from . import sms
from .models import ConversationReadState, NotificationEvent, OpsAlert

Kind = NotificationEvent.Kind


class PushAdapter:
    def send(self, user, *, title, body) -> bool:
        """Retourne True si le fournisseur a accepté la notification."""
        raise NotImplementedError


class ConsolePushAdapter(PushAdapter):
    def send(self, user, *, title, body):
        if not settings.DEBUG:
            raise RuntimeError("Le push console est réservé au développement.")
        print(f"Push ToutPrès (console) : {title}")
        return True


class DisabledPushAdapter(PushAdapter):
    """Aucun service push configuré : la notification n'est jamais délivrée par push."""

    def send(self, user, *, title, body):
        return False


class MockPushAdapter(PushAdapter):
    sent = []
    deliver = True

    def send(self, user, *, title, body):
        MockPushAdapter.sent.append((user.pk, title))
        return MockPushAdapter.deliver


def get_push_adapter():
    backend = settings.PUSH_BACKEND
    if backend == "console":
        return ConsolePushAdapter()
    if backend == "disabled":
        return DisabledPushAdapter()
    if backend == "mock" and settings.DEBUG:
        return MockPushAdapter()
    raise RuntimeError(f"Backend push non pris en charge : {backend}")


def notify(user, *, kind, title, body):
    now = timezone.now()
    event = NotificationEvent.objects.create(
        recipient=user,
        kind=kind,
        title=title[:120],
        body=body[:300],
    )
    if get_push_adapter().send(user, title=title, body=body):
        event.push_delivered_at = now
    else:
        event.sms_due_at = now + timedelta(minutes=settings.NOTIFICATION_SMS_FALLBACK_MINUTES)
    event.save(update_fields=["push_delivered_at", "sms_due_at"])
    return event


def mark_push_delivered(event):
    if event.push_delivered_at is None:
        event.push_delivered_at = timezone.now()
        event.sms_due_at = None
        event.save(update_fields=["push_delivered_at", "sms_due_at"])


def dispatch_sms_fallbacks(now=None):
    """Envoie le SMS de secours des notifications non délivrées à l'échéance."""
    now = now or timezone.now()
    due = NotificationEvent.objects.select_related("recipient").filter(
        push_delivered_at__isnull=True,
        sms_sent_at__isnull=True,
        sms_due_at__isnull=False,
        sms_due_at__lte=now,
    )
    sent = 0
    for event in due:
        try:
            sms.send_notification_sms(event.recipient.phone_number, event.body)
        except Exception:
            OpsAlert.objects.create(
                kind=OpsAlert.Kind.NOTIFICATION_UNDELIVERED,
                message="Notification non délivrée par push ni par SMS.",
            )
            event.sms_due_at = None
            event.save(update_fields=["sms_due_at"])
            continue
        event.sms_sent_at = now
        event.save(update_fields=["sms_sent_at"])
        sent += 1
    return sent


def recipient_has_active_screen(user, conversation, now=None):
    """Vrai si le destinataire a consulté la conversation dans le délai d'écran actif."""
    now = now or timezone.now()
    return ConversationReadState.objects.filter(
        conversation=conversation,
        user=user,
        last_seen_at__gte=now - timedelta(seconds=settings.ACTIVE_SCREEN_SECONDS),
    ).exists()
