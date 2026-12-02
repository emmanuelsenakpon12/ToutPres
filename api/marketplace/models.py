import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.contrib.gis.db import models as gis_models
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone_number, role, password=None, **extra_fields):
        if not phone_number:
            raise ValueError("Un numéro de téléphone est requis.")
        user = self.model(phone_number=phone_number, role=role, **extra_fields)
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
    phone_number = models.CharField(max_length=12, unique=True)
    role = models.CharField(max_length=12, choices=Role.choices)
    is_phone_verified = models.BooleanField(default=False)
    objects = UserManager()
    USERNAME_FIELD = "phone_number"
    REQUIRED_FIELDS = []


class OneTimeCode(models.Model):
    phone_number = models.CharField(max_length=12, db_index=True)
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
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(User, on_delete=models.PROTECT)
    body = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
