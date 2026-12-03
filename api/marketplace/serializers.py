import re
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.gis.geos import Point
from django.db import transaction
from django.db.models import Avg, Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    Category,
    Conversation,
    Message,
    OneTimeCode,
    Order,
    Proposal,
    ProviderProfile,
    ProviderSubscription,
    Review,
    ServiceRequest,
    UserReport,
    build_account_key,
)
from .sms import generate_otp, send_otp

User = get_user_model()
COMPLETED_ORDER_STATUSES = [
    Order.Status.SERVICE_CONFIRMED,
    Order.Status.PAYOUT_PENDING,
    Order.Status.PAYOUT_SENT,
]
PHONE_PATTERN = re.compile(r"^\+229\d{8}$")


class RegisterSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=12)
    role = serializers.ChoiceField(choices=User.Role.choices)

    def validate_phone_number(self, value):
        if not PHONE_PATTERN.fullmatch(value):
            raise serializers.ValidationError("Utilisez le format +229 suivi de 8 chiffres.")
        return value

    def create(self, validated_data):
        phone_number = validated_data["phone_number"]
        role = validated_data["role"]
        # Un même numéro peut avoir un compte client et un compte prestataire.
        user, created = User.objects.get_or_create(
            account_key=build_account_key(phone_number, role),
            defaults={"phone_number": phone_number, "role": role, "is_active": False},
        )
        if created and role == User.Role.PROVIDER:
            ProviderProfile.objects.create(user=user, display_name="Prestataire")
        code = generate_otp()
        OneTimeCode.objects.filter(
            phone_number=phone_number,
            role=role,
            purpose="login",
            consumed_at__isnull=True,
        ).update(consumed_at=timezone.now())
        OneTimeCode.objects.create(
            phone_number=phone_number,
            role=role,
            code_hash=make_password(code),
            purpose="login",
            expires_at=timezone.now() + timedelta(seconds=settings.OTP_EXPIRY_SECONDS),
        )
        send_otp(phone_number, code)
        return user


class VerifyCodeSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=12)
    role = serializers.ChoiceField(choices=User.Role.choices)
    code = serializers.RegexField(r"^\d{6}$")

    def validate(self, attrs):
        if not PHONE_PATTERN.fullmatch(attrs["phone_number"]):
            raise serializers.ValidationError(
                {"phone_number": "Utilisez le format +229 suivi de 8 chiffres."}
            )
        error = None
        with transaction.atomic():
            challenge = (
                OneTimeCode.objects.select_for_update()
                .filter(
                    phone_number=attrs["phone_number"],
                    role=attrs["role"],
                    purpose="login",
                )
                .order_by("-created_at")
                .first()
            )
            if challenge is None or not challenge.is_usable:
                error = serializers.ValidationError({"code": "Code invalide ou expiré."})
            else:
                challenge.attempts += 1
                challenge.save(update_fields=["attempts"])
                if not check_password(attrs["code"], challenge.code_hash):
                    error = serializers.ValidationError({"code": "Code invalide ou expiré."})
                else:
                    challenge.consumed_at = timezone.now()
                    challenge.save(update_fields=["consumed_at"])
                    user = User.objects.filter(
                        account_key=build_account_key(attrs["phone_number"], attrs["role"])
                    ).first()
                    if user is None:
                        error = serializers.ValidationError({"code": "Code invalide ou expiré."})
                    else:
                        user.is_phone_verified = True
                        user.is_active = True
                        user.save(update_fields=["is_phone_verified", "is_active"])
                        refresh = RefreshToken.for_user(user)
                        attrs["tokens"] = {
                            "access": str(refresh.access_token),
                            "refresh": str(refresh),
                        }
                        attrs["user"] = user
        if error is not None:
            raise error
        return attrs


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "phone_number", "role", "is_phone_verified"]
        read_only_fields = fields


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]
        read_only_fields = fields


class ProviderSearchSerializer(serializers.ModelSerializer):
    categories = CategorySerializer(many=True, read_only=True)
    distance_km = serializers.SerializerMethodField()
    rating_average = serializers.SerializerMethodField()
    rating_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ProviderProfile
        fields = [
            "id",
            "display_name",
            "description",
            "public_area",
            "categories",
            "distance_km",
            "rating_average",
            "rating_count",
        ]

    def get_distance_km(self, obj) -> int | None:
        distance = getattr(obj, "distance", None)
        if distance is None:
            return None
        return int(round(distance.km))

    def get_rating_average(self, obj) -> float | None:
        average = getattr(obj, "rating_average", None)
        return round(float(average), 1) if average is not None else None


class ServiceRequestSerializer(serializers.ModelSerializer):
    category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.filter(is_active=True),
    )
    latitude = serializers.FloatField(write_only=True, required=False, min_value=-90, max_value=90)
    longitude = serializers.FloatField(
        write_only=True,
        required=False,
        min_value=-180,
        max_value=180,
    )

    class Meta:
        model = ServiceRequest
        fields = [
            "id",
            "category",
            "title",
            "description",
            "public_area",
            "latitude",
            "longitude",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "status", "created_at"]

    def validate(self, attrs):
        if ("latitude" in attrs) != ("longitude" in attrs):
            raise serializers.ValidationError(
                {"location": "La latitude et la longitude doivent être fournies ensemble."}
            )
        return attrs

    def create(self, validated_data):
        latitude = validated_data.pop("latitude", None)
        longitude = validated_data.pop("longitude", None)
        if latitude is not None and longitude is not None:
            validated_data["location"] = Point(longitude, latitude, srid=4326)
        return ServiceRequest.objects.create(client=self.context["request"].user, **validated_data)


class ProposalSerializer(serializers.ModelSerializer):
    price_xof = serializers.IntegerField(min_value=1)
    provider_name = serializers.SerializerMethodField()

    class Meta:
        model = Proposal
        fields = ["id", "message", "price_xof", "status", "provider_name", "created_at"]
        read_only_fields = ["id", "status", "provider_name", "created_at"]

    def get_provider_name(self, obj) -> str:
        profile = getattr(obj.provider, "provider_profile", None)
        return profile.display_name if profile else "Prestataire"

    def validate(self, attrs):
        request = self.context["service_request"]
        user = self.context["request"].user
        profile = getattr(user, "provider_profile", None)
        if request.status != ServiceRequest.Status.OPEN:
            raise serializers.ValidationError(
                {"request": "Cette demande n’accepte plus de propositions."}
            )
        if (
            profile is None
            or profile.verification_status != ProviderProfile.VerificationStatus.VERIFIED
        ):
            raise PermissionDenied("Seuls les prestataires vérifiés peuvent répondre.")
        if Proposal.objects.filter(request=request, provider=user).exists():
            raise serializers.ValidationError(
                {"request": "Vous avez déjà répondu à cette demande."}
            )

        now = timezone.localtime()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        next_month = (month_start + timedelta(days=32)).replace(day=1)
        monthly_responses = Proposal.objects.filter(
            provider=user,
            created_at__gte=month_start,
            created_at__lt=next_month,
        ).count()
        subscription_active = (
            ProviderSubscription.objects.filter(
                provider=user,
                status=ProviderSubscription.Status.ACTIVE,
                starts_at__lte=timezone.now(),
            )
            .filter(Q(ends_at__isnull=True) | Q(ends_at__gt=timezone.now()))
            .exists()
        )
        if monthly_responses >= settings.FREE_RESPONSES_PER_MONTH and not subscription_active:
            raise PermissionDenied("Votre quota gratuit de réponses est atteint pour ce mois.")
        return attrs

    def create(self, validated_data):
        return Proposal.objects.create(
            request=self.context["service_request"],
            provider=self.context["request"].user,
            **validated_data,
        )


class ConversationSerializer(serializers.ModelSerializer):
    request_id = serializers.UUIDField(read_only=True)
    request_title = serializers.CharField(source="request.title", read_only=True)
    public_area = serializers.CharField(source="request.public_area", read_only=True)
    counterpart_name = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "request_id",
            "request_title",
            "public_area",
            "counterpart_name",
            "created_at",
        ]
        read_only_fields = fields

    def get_counterpart_name(self, obj) -> str:
        user = self.context["request"].user
        if obj.client_id == user.id:
            profile = getattr(obj.provider, "provider_profile", None)
            return profile.display_name if profile else "Prestataire"
        return "Client"


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ["id", "body", "kind", "metadata", "sender_name", "created_at"]
        read_only_fields = ["id", "kind", "metadata", "sender_name", "created_at"]

    def validate_body(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Le message ne peut pas être vide.")
        return value

    def get_sender_name(self, obj) -> str:
        if obj.sender is None:
            return "ToutPrès"
        profile = getattr(obj.sender, "provider_profile", None)
        if profile:
            return profile.display_name
        return "Client"

    def create(self, validated_data):
        return Message.objects.create(
            conversation=self.context["conversation"],
            sender=self.context["request"].user,
            **validated_data,
        )


class OrderSerializer(serializers.ModelSerializer):
    request_id = serializers.UUIDField(read_only=True)
    request_title = serializers.CharField(source="request.title", read_only=True)
    held_balance_xof = serializers.SerializerMethodField()
    start_code_locked = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "request_id",
            "request_title",
            "amount_xof",
            "commission_xof",
            "status",
            "held_balance_xof",
            "scheduled_for",
            "started_at",
            "no_show_contest_deadline",
            "start_code_locked",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_held_balance_xof(self, obj) -> int:
        from .finance import get_held_balance

        return get_held_balance(obj)

    def get_start_code_locked(self, obj) -> bool:
        return obj.start_code_locked_at is not None


class StartCodeResponseSerializer(serializers.Serializer):
    start_code = serializers.CharField(help_text="Code à 4 chiffres, affiché une seule fois.")


class StartOrderSerializer(serializers.Serializer):
    code = serializers.RegexField(r"^\d{4}$", error_messages={"invalid": "Saisissez 4 chiffres."})
    latitude = serializers.FloatField(required=False, allow_null=True)
    longitude = serializers.FloatField(required=False, allow_null=True)


class PaymentWebhookSerializer(serializers.Serializer):
    event_id = serializers.CharField(max_length=128)
    provider_reference = serializers.UUIDField()
    amount_xof = serializers.IntegerField(min_value=1)


class DisputeResolutionSerializer(serializers.Serializer):
    resolution = serializers.ChoiceField(choices=["release", "refund", "split"])
    reason = serializers.CharField(max_length=1000, allow_blank=False)
    refund_xof = serializers.IntegerField(min_value=1, required=False)

    def validate(self, attrs):
        if attrs["resolution"] == "split" and "refund_xof" not in attrs:
            raise serializers.ValidationError(
                {"refund_xof": "Le montant remboursé est requis pour un partage."}
            )
        if attrs["resolution"] != "split" and "refund_xof" in attrs:
            raise serializers.ValidationError(
                {"refund_xof": "Ce montant n'est accepté que pour un partage."}
            )
        return attrs


class DisputeCreateSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=1000, allow_blank=False)


class MockPayoutResultSerializer(serializers.Serializer):
    succeeded = serializers.BooleanField()
    error = serializers.CharField(max_length=240, required=False, allow_blank=True)


class MockPayoutResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.CharField()
    attempts = serializers.IntegerField()


class PaymentAttemptResponseSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    status = serializers.CharField()
    amount_xof = serializers.IntegerField()
    expires_at = serializers.DateTimeField()
    checkout_url = serializers.CharField()


class PaymentWebhookResponseSerializer(serializers.Serializer):
    processed = serializers.BooleanField()


class PaymentSimulationResponseSerializer(serializers.Serializer):
    status = serializers.CharField()


class OrderAcceptanceSerializer(serializers.Serializer):
    proposal = ProposalSerializer()
    order = OrderSerializer()


class OrderConfirmationResponseSerializer(serializers.Serializer):
    order = OrderSerializer()
    released = serializers.BooleanField()


class DisputeCreateResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.CharField()


class DisputeResolutionResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.CharField()
    resolution = serializers.CharField()
    order_status = serializers.CharField()


class PrivacyResponseSerializer(serializers.Serializer):
    detail = serializers.CharField()


class ProviderProfileSerializer(serializers.ModelSerializer):
    categories = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Category.objects.filter(is_active=True),
        required=False,
    )

    class Meta:
        model = ProviderProfile
        fields = [
            "display_name",
            "description",
            "public_area",
            "categories",
            "verification_status",
        ]
        read_only_fields = ["verification_status"]


class ReviewCreateSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(max_length=1000, required=False, allow_blank=True)


class ReviewSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ["id", "rating", "comment", "author_name", "is_mine", "created_at"]
        read_only_fields = fields

    def get_author_name(self, obj) -> str:
        profile = getattr(obj.author, "provider_profile", None)
        return profile.display_name if profile else "Client"

    def get_is_mine(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.author_id == request.user.pk)


class ProviderDetailSerializer(serializers.ModelSerializer):
    """Fiche publique d'un prestataire vérifié : aucune donnée de contact ni position précise."""

    categories = CategorySerializer(many=True, read_only=True)
    rating_average = serializers.SerializerMethodField()
    rating_count = serializers.SerializerMethodField()
    completed_jobs_count = serializers.SerializerMethodField()
    realisations = serializers.SerializerMethodField()
    reviews = serializers.SerializerMethodField()

    class Meta:
        model = ProviderProfile
        fields = [
            "id",
            "display_name",
            "description",
            "public_area",
            "categories",
            "rating_average",
            "rating_count",
            "completed_jobs_count",
            "realisations",
            "reviews",
        ]
        read_only_fields = fields

    def _received_reviews(self, obj):
        return Review.objects.filter(recipient=obj.user).order_by("-created_at")

    def get_rating_average(self, obj) -> float | None:
        average = self._received_reviews(obj).aggregate(value=Avg("rating"))["value"]
        return round(average, 1) if average is not None else None

    def get_rating_count(self, obj) -> int:
        return self._received_reviews(obj).count()

    def _completed_orders(self, obj):
        return (
            Order.objects.filter(provider=obj.user, status__in=COMPLETED_ORDER_STATUSES)
            .select_related("request__category")
            .order_by("-service_confirmed_at", "-updated_at")
        )

    def get_completed_jobs_count(self, obj) -> int:
        return self._completed_orders(obj).count()

    def get_realisations(self, obj) -> list[dict]:
        # Catégorie et date uniquement : ni titre de demande, ni client, ni adresse.
        return [
            {
                "category": order.request.category.name,
                "completed_at": order.service_confirmed_at or order.updated_at,
            }
            for order in self._completed_orders(obj)[:20]
        ]

    def get_reviews(self, obj) -> list[dict]:
        reviews = self._received_reviews(obj).select_related("author__provider_profile")[:20]
        return ReviewSerializer(reviews, many=True, context=self.context).data


class UserReportSerializer(serializers.ModelSerializer):
    reported_user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
    )
    service_request = serializers.PrimaryKeyRelatedField(
        queryset=ServiceRequest.objects.all(),
        required=False,
    )

    class Meta:
        model = UserReport
        fields = [
            "id",
            "reported_user",
            "service_request",
            "reason",
            "details",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "status", "created_at"]

    def validate(self, attrs):
        reporter = self.context["request"].user
        reported_user = attrs.get("reported_user")
        service_request = attrs.get("service_request")
        if reported_user is None and service_request is None:
            raise serializers.ValidationError("Un utilisateur ou une demande doit être signalé.")
        if reported_user and reported_user.pk == reporter.pk:
            raise serializers.ValidationError(
                {"reported_user": "Vous ne pouvez pas vous signaler vous-même."}
            )
        if service_request:
            related = (
                service_request.client_id == reporter.pk
                or Proposal.objects.filter(
                    request=service_request,
                    provider=reporter,
                ).exists()
            )
            if not related:
                raise serializers.ValidationError(
                    {"service_request": "Cette demande ne vous concerne pas."}
                )
            if reported_user and reported_user.pk not in (
                service_request.client_id,
                *service_request.proposals.values_list("provider_id", flat=True),
            ):
                raise serializers.ValidationError(
                    {"reported_user": "Cet utilisateur n'est pas lié à la demande."}
                )
        elif reported_user:
            related = Conversation.objects.filter(
                Q(client=reporter, provider=reported_user)
                | Q(client=reported_user, provider=reporter)
            ).exists()
            if not related:
                raise serializers.ValidationError(
                    {"reported_user": "Vous ne pouvez signaler qu'un interlocuteur."}
                )
        return attrs

    def create(self, validated_data):
        return UserReport.objects.create(
            reporter=self.context["request"].user,
            **validated_data,
        )


class PrivacyDeletionSerializer(serializers.Serializer):
    confirm = serializers.BooleanField()

    def validate_confirm(self, value):
        if not value:
            raise serializers.ValidationError("Confirmez la demande de suppression.")
        return value
