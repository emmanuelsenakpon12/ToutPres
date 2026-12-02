import re
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.gis.geos import Point
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Category, OneTimeCode, Proposal, ProviderProfile, ServiceRequest
from .sms import generate_otp, send_otp

User = get_user_model()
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
        user, created = User.objects.get_or_create(
            phone_number=phone_number,
            defaults={"role": role, "is_active": False},
        )
        if not created and user.role != role:
            raise serializers.ValidationError(
                {"role": "Ce numéro est déjà associé à un autre type de compte."}
            )
        if created and role == User.Role.PROVIDER:
            ProviderProfile.objects.create(user=user, display_name="Prestataire")
        code = generate_otp()
        OneTimeCode.objects.filter(
            phone_number=phone_number,
            purpose="login",
            consumed_at__isnull=True,
        ).update(consumed_at=timezone.now())
        OneTimeCode.objects.create(
            phone_number=phone_number,
            code_hash=make_password(code),
            purpose="login",
            expires_at=timezone.now() + timedelta(seconds=settings.OTP_EXPIRY_SECONDS),
        )
        send_otp(phone_number, code)
        return user


class VerifyCodeSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=12)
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
                .filter(phone_number=attrs["phone_number"], purpose="login")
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
                    user = User.objects.filter(phone_number=attrs["phone_number"]).first()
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

    class Meta:
        model = ProviderProfile
        fields = ["id", "display_name", "description", "public_area", "categories", "distance_km"]

    def get_distance_km(self, obj):
        distance = getattr(obj, "distance", None)
        if distance is None:
            return None
        return int(round(distance.km))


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

    def get_provider_name(self, obj):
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
        if monthly_responses >= settings.FREE_RESPONSES_PER_MONTH:
            raise PermissionDenied("Votre quota gratuit de réponses est atteint pour ce mois.")
        return attrs

    def create(self, validated_data):
        return Proposal.objects.create(
            request=self.context["service_request"],
            provider=self.context["request"].user,
            **validated_data,
        )
