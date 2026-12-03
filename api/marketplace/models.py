import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.contrib.gis.db import models as gis_models
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


def build_account_key(phone_number, role):
    """Identifiant unique d'un compte : un même numéro peut avoir un compte par rôle."""
    return f"{phone_number}:{role}"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone_number, role, password=None, **extra_fields):
        if not phone_number:
            raise ValueError("Un numéro de téléphone est requis.")
        user = self.model(
            phone_number=phone_number,
            role=role,
            account_key=build_account_key(phone_number, role),
            **extra_fields,
        )
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, phone_number, role=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Un superutilisateur doit avoir is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Un superutilisateur doit avoir is_superuser=True.")
        if role is None:
            role = "client"
        return self.create_user(phone_number, role, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        CLIENT = "client", "Client"
        PROVIDER = "provider", "Prestataire"

    username = None
    phone_number = models.CharField(max_length=12, db_index=True)
    role = models.CharField(max_length=12, choices=Role.choices)
    # Un compte par (numéro, rôle) : sert d'identifiant de connexion Django.
    account_key = models.CharField(max_length=32, unique=True, editable=False)
    is_phone_verified = models.BooleanField(default=False)
    objects = UserManager()
    USERNAME_FIELD = "account_key"
    REQUIRED_FIELDS = ["phone_number", "role"]

    def save(self, *args, **kwargs):
        self.account_key = build_account_key(self.phone_number, self.role)
        super().save(*args, **kwargs)


class OneTimeCode(models.Model):
    phone_number = models.CharField(max_length=12, db_index=True)
    role = models.CharField(max_length=12, choices=User.Role.choices, default=User.Role.CLIENT)
    code_hash = models.CharField(max_length=128)
    purpose = models.CharField(max_length=16, default="login")
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["phone_number", "purpose", "expires_at"])]

    @property
    def is_usable(self):
        return (
            self.consumed_at is None
            and self.expires_at > timezone.now()
            and self.attempts < settings.OTP_MAX_ATTEMPTS
        )


class ProviderProfile(models.Model):
    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "En attente"
        VERIFIED = "verified", "Vérifié"
        SUSPENDED = "suspended", "Suspendu"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="provider_profile")
    display_name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    categories = models.ManyToManyField("Category", related_name="providers", blank=True)
    verification_status = models.CharField(
        max_length=12,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
    )
    location = gis_models.PointField(geography=True, null=True, blank=True, srid=4326)
    public_area = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ProviderSubscription(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        CANCELLED = "cancelled", "Annulée"

    provider = models.OneToOneField(
        User,
        on_delete=models.PROTECT,
        related_name="subscription",
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.INACTIVE)
    monthly_price_xof = models.PositiveBigIntegerField(default=0)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(unique=True)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class ServiceRequest(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Ouverte"
        ACCEPTED = "accepted", "Acceptée"
        COMPLETED = "completed", "Terminée"
        CANCELLED = "cancelled", "Annulée"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(User, on_delete=models.PROTECT, related_name="service_requests")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="requests")
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=2000)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    location = gis_models.PointField(geography=True, null=True, blank=True, srid=4326)
    public_area = models.CharField(max_length=120)
    preferred_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Proposal(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        ACCEPTED = "accepted", "Acceptée"
        REJECTED = "rejected", "Refusée"

    request = models.ForeignKey(ServiceRequest, on_delete=models.CASCADE, related_name="proposals")
    provider = models.ForeignKey(User, on_delete=models.PROTECT, related_name="proposals")
    message = models.CharField(max_length=1000)
    price_xof = models.PositiveBigIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["request", "provider"], name="unique_provider_proposal")
        ]


class Conversation(models.Model):
    request = models.OneToOneField(
        ServiceRequest,
        on_delete=models.PROTECT,
        related_name="conversation",
    )
    client = models.ForeignKey(User, on_delete=models.PROTECT, related_name="client_conversations")
    provider = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="provider_conversations",
    )
    created_at = models.DateTimeField(auto_now_add=True)


class Message(models.Model):
    class Kind(models.TextChoices):
        TEXT = "text", "Message"
        PAYMENT_LINK = "payment_link", "Lien de paiement"
        SYSTEM = "system", "Information ToutPrès"

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT)
    body = models.CharField(max_length=2000)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.TEXT)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Order(models.Model):
    class Status(models.TextChoices):
        AWAITING_PAYMENT = "awaiting_payment", "Paiement en attente"
        PAID_HELD = "paid_held", "Paiement sécurisé"
        STARTED = "started", "Prestation démarrée"
        NO_SHOW_REVIEW = "no_show_review", "Réexamen sans démarrage"
        SERVICE_CONFIRMED = "service_confirmed", "Prestation confirmée"
        PAYOUT_PENDING = "payout_pending", "Reversement en attente"
        PAYOUT_FAILED = "payout_failed", "Reversement échoué"
        PAYOUT_SENT = "payout_sent", "Reversement effectué"
        DISPUTED = "disputed", "En litige"
        PARTIALLY_REFUNDED = "partially_refunded", "Partiellement remboursée"
        REFUNDED = "refunded", "Remboursée"
        CANCELLED = "cancelled", "Annulée"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.OneToOneField(
        ServiceRequest,
        on_delete=models.PROTECT,
        related_name="order",
    )
    proposal = models.OneToOneField(Proposal, on_delete=models.PROTECT, related_name="order")
    client = models.ForeignKey(User, on_delete=models.PROTECT, related_name="client_orders")
    provider = models.ForeignKey(User, on_delete=models.PROTECT, related_name="provider_orders")
    amount_xof = models.PositiveBigIntegerField()
    commission_xof = models.PositiveBigIntegerField()
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.AWAITING_PAYMENT,
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    service_confirmation_requested_at = models.DateTimeField(null=True, blank=True)
    service_confirmed_at = models.DateTimeField(null=True, blank=True)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    start_code_hash = models.CharField(max_length=128, blank=True)
    start_code_failures = models.PositiveSmallIntegerField(default=0)
    start_code_locked_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    start_approx_location = gis_models.PointField(geography=True, null=True, blank=True, srid=4326)
    no_show_contest_deadline = models.DateTimeField(null=True, blank=True)
    no_show_contested_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount_xof__gt=0),
                name="order_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(commission_xof__lte=models.F("amount_xof")),
                name="order_commission_not_above_amount",
            ),
        ]


class PaymentAttempt(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        SUCCEEDED = "succeeded", "Réussi"
        FAILED = "failed", "Échoué"
        EXPIRED = "expired", "Expiré"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payment_attempts")
    provider = models.CharField(max_length=16, default="mock")
    provider_reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    checkout_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    amount_xof = models.PositiveBigIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    expires_at = models.DateTimeField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class LedgerTransaction(models.Model):
    class Kind(models.TextChoices):
        COLLECTION = "collection", "Encaissement"
        RELEASE = "release", "Libération"
        REFUND = "refund", "Remboursement"
        PAYOUT = "payout", "Reversement"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="ledger_transactions")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    idempotency_key = models.CharField(max_length=128, unique=True)
    reason = models.CharField(max_length=500)
    actor = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="financial_actions",
    )
    created_at = models.DateTimeField(auto_now_add=True)


class LedgerEntry(models.Model):
    class Account(models.TextChoices):
        CASH_CLEARING = "cash_clearing", "Compte de collecte simulé"
        ESCROW_PAYABLE = "escrow_payable", "Fonds retenus"
        PLATFORM_REVENUE = "platform_revenue", "Commission plateforme"
        PROVIDER_PAYABLE = "provider_payable", "Somme due au prestataire"

    class Side(models.TextChoices):
        DEBIT = "debit", "Débit"
        CREDIT = "credit", "Crédit"

    transaction = models.ForeignKey(
        LedgerTransaction,
        on_delete=models.PROTECT,
        related_name="entries",
    )
    account = models.CharField(max_length=24, choices=Account.choices)
    side = models.CharField(max_length=6, choices=Side.choices)
    amount_xof = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default="XOF")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(amount_xof__gt=0),
                name="ledger_entry_amount_positive",
            ),
        ]


class PaymentWebhookEvent(models.Model):
    provider = models.CharField(max_length=16, default="mock")
    provider_event_id = models.CharField(max_length=128, unique=True)
    payload_sha256 = models.CharField(max_length=64)
    processed_at = models.DateTimeField(auto_now_add=True)


class Payout(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        SENT = "sent", "Envoyé"
        FAILED = "failed", "Échoué"

    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="payout")
    amount_xof = models.PositiveBigIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    provider_reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    last_error = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class Refund(models.Model):
    class Reason(models.TextChoices):
        CLIENT_CANCELLATION = "client_cancellation", "Annulation client"
        PROVIDER_CANCELLATION = "provider_cancellation", "Annulation prestataire"
        DISPUTE_RESOLUTION = "dispute_resolution", "Résolution de litige"
        NO_SHOW = "no_show", "Prestation non démarrée"

    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="refund")
    amount_xof = models.PositiveBigIntegerField()
    fee_xof = models.PositiveBigIntegerField(default=0)
    reason = models.CharField(max_length=24, choices=Reason.choices)
    idempotency_key = models.CharField(max_length=128, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Dispute(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Ouvert"
        RESOLVED = "resolved", "Résolu"

    class Resolution(models.TextChoices):
        RELEASE = "release", "Libérer au prestataire"
        REFUND = "refund", "Rembourser le client"
        SPLIT = "split", "Partager les fonds"

    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="dispute")
    opened_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="opened_disputes")
    reason = models.CharField(max_length=1000)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    resolution = models.CharField(max_length=12, choices=Resolution.choices, blank=True)
    refund_xof = models.PositiveBigIntegerField(null=True, blank=True)
    resolution_reason = models.CharField(max_length=1000, blank=True)
    resolved_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="resolved_disputes",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)


class Review(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="reviews")
    author = models.ForeignKey(User, on_delete=models.PROTECT, related_name="written_reviews")
    recipient = models.ForeignKey(User, on_delete=models.PROTECT, related_name="received_reviews")
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["order", "author"], name="unique_review_per_author"),
            models.CheckConstraint(
                condition=Q(rating__gte=1) & Q(rating__lte=5),
                name="review_rating_between_one_and_five",
            ),
        ]


class PrivacyRequest(models.Model):
    class Kind(models.TextChoices):
        EXPORT = "export", "Export des données"
        DELETION = "deletion", "Suppression du compte"

    class Status(models.TextChoices):
        RECEIVED = "received", "Reçue"
        COMPLETED = "completed", "Terminée"

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="privacy_requests")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.RECEIVED)
    created_at = models.DateTimeField(auto_now_add=True)


class UserReport(models.Model):
    reporter = models.ForeignKey(User, on_delete=models.PROTECT, related_name="reports")
    reported_user = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reports_against",
    )
    service_request = models.ForeignKey(
        ServiceRequest,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reports",
    )
    reason = models.CharField(max_length=80)
    details = models.CharField(max_length=1000, blank=True)
    status = models.CharField(max_length=12, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)


class FinancialAuditEvent(models.Model):
    """Journal d'audit append-only des actions financières et de sécurité."""

    order = models.ForeignKey(
        Order,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="audit_events",
    )
    actor = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="financial_audit_events",
    )
    action = models.CharField(max_length=64)
    reason = models.CharField(max_length=500, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class OpsAlert(models.Model):
    """Alerte à traiter par l'équipe back-office."""

    class Kind(models.TextChoices):
        START_CODE_LOCKED = "start_code_locked", "Code de démarrage bloqué"
        PAYOUT_FAILED = "payout_failed", "Reversement en échec"
        NO_SHOW_CONTESTED = "no_show_contested", "Réexamen contesté"
        NOTIFICATION_UNDELIVERED = "notification_undelivered", "Notification non délivrée"

    kind = models.CharField(max_length=40, choices=Kind.choices)
    order = models.ForeignKey(
        Order,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="ops_alerts",
    )
    message = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="acknowledged_ops_alerts",
    )

    class Meta:
        ordering = ["-created_at"]


class NotificationEvent(models.Model):
    """Notification enregistrée avant envoi ; relancée par SMS si non délivrée."""

    class Kind(models.TextChoices):
        PROPOSAL_RECEIVED = "proposal_received", "Nouvelle proposition"
        PROPOSAL_ACCEPTED = "proposal_accepted", "Proposition acceptée"
        MESSAGE_RECEIVED = "message_received", "Nouveau message"
        PAYMENT_LINK = "payment_link", "Lien de paiement"
        SERVICE_STARTED = "service_started", "Prestation démarrée"
        NO_SHOW_REVIEW = "no_show_review", "Réexamen sans démarrage"

    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notification_events",
    )
    kind = models.CharField(max_length=32, choices=Kind.choices)
    title = models.CharField(max_length=120)
    body = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)
    push_delivered_at = models.DateTimeField(null=True, blank=True)
    sms_due_at = models.DateTimeField(null=True, blank=True)
    sms_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["sms_due_at", "sms_sent_at"])]


class ConversationReadState(models.Model):
    """Dernière consultation d'une conversation par un participant (écran actif)."""

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="read_states",
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="conversation_reads")
    last_seen_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "user"],
                name="unique_conversation_read_state",
            )
        ]
