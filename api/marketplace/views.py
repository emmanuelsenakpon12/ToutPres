from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Category, Conversation, Proposal, ProviderProfile, ServiceRequest, User
from .serializers import (
    CategorySerializer,
    ProposalSerializer,
    ProviderSearchSerializer,
    RegisterSerializer,
    ServiceRequestSerializer,
    UserSerializer,
    VerifyCodeSerializer,
)


class RegisterView(generics.GenericAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_scope = "otp_register"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"detail": "Si le numéro est valide, un code de vérification a été envoyé."},
            status=status.HTTP_202_ACCEPTED,
        )


class VerifyCodeView(generics.GenericAPIView):
    serializer_class = VerifyCodeSerializer
    permission_classes = [permissions.AllowAny]
    throttle_scope = "otp_verify"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(
            {
                "tokens": serializer.validated_data["tokens"],
                "user": UserSerializer(serializer.validated_data["user"]).data,
            }
        )


class CurrentProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class CategoryListView(generics.ListAPIView):
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]
    queryset = Category.objects.filter(is_active=True)


class ProviderSearchView(generics.ListAPIView):
    serializer_class = ProviderSearchSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = ProviderProfile.objects.filter(
            verification_status=ProviderProfile.VerificationStatus.VERIFIED
        ).prefetch_related("categories")
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(categories__slug=category)

        latitude = self.request.query_params.get("latitude")
        longitude = self.request.query_params.get("longitude")
        radius = self.request.query_params.get("radius_km", "10")
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError(
                {"location": "La latitude et la longitude doivent être fournies ensemble."}
            )
        try:
            radius_km = float(radius)
        except ValueError as exc:
            raise serializers.ValidationError(
                {"radius_km": "Le rayon doit être un nombre."}
            ) from exc
        if not 1 <= radius_km <= 50:
            raise serializers.ValidationError(
                {"radius_km": "Le rayon doit être compris entre 1 et 50 km."}
            )
        if latitude is None:
            return queryset

        try:
            point = Point(float(longitude), float(latitude), srid=4326)
        except (TypeError, ValueError) as exc:
            raise serializers.ValidationError({"location": "Coordonnées invalides."}) from exc
        if not -180 <= point.x <= 180 or not -90 <= point.y <= 90:
            raise serializers.ValidationError({"location": "Coordonnées hors limites."})
        return (
            queryset.filter(location__dwithin=(point, D(km=radius_km)))
            .annotate(distance=Distance("location", point))
            .order_by("distance")
        )


class ServiceRequestListCreateView(generics.ListCreateAPIView):
    serializer_class = ServiceRequestSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == User.Role.CLIENT:
            return ServiceRequest.objects.filter(client=user).select_related("category")
        if (
            user.role == User.Role.PROVIDER
            and getattr(
                getattr(user, "provider_profile", None),
                "verification_status",
                None,
            )
            == ProviderProfile.VerificationStatus.VERIFIED
        ):
            return ServiceRequest.objects.filter(
                status=ServiceRequest.Status.OPEN,
            ).select_related("category")
        else:
            return ServiceRequest.objects.none()

    def create(self, request, *args, **kwargs):
        if request.user.role != User.Role.CLIENT:
            return Response(
                {"detail": "Seuls les clients peuvent publier une demande."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().create(request, *args, **kwargs)


class RequestProposalListCreateView(generics.ListCreateAPIView):
    serializer_class = ProposalSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_service_request(self, *, lock=False):
        queryset = ServiceRequest.objects
        if lock:
            queryset = queryset.select_for_update()
        return get_object_or_404(queryset, pk=self.kwargs["request_id"])

    def get_queryset(self):
        service_request = self.get_service_request()
        self.service_request = service_request
        user = self.request.user
        if user.role == User.Role.CLIENT and service_request.client_id == user.id:
            return service_request.proposals.select_related("provider__provider_profile")
        if user.role == User.Role.PROVIDER:
            return service_request.proposals.filter(provider=user).select_related(
                "provider__provider_profile"
            )
        return Proposal.objects.none()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if not hasattr(self, "service_request"):
            self.service_request = self.get_service_request()
        context["service_request"] = self.service_request
        return context

    def create(self, request, *args, **kwargs):
        if request.user.role != User.Role.PROVIDER:
            return Response(
                {"detail": "Seuls les prestataires peuvent envoyer une proposition."},
                status=status.HTTP_403_FORBIDDEN,
            )
        with transaction.atomic():
            self.service_request = self.get_service_request(lock=True)
            User.objects.select_for_update().get(pk=request.user.pk)
            return super().create(request, *args, **kwargs)


class AcceptProposalView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != User.Role.CLIENT:
            return Response(
                {"detail": "Seul le client peut accepter une proposition."},
                status=status.HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():
            proposal = get_object_or_404(
                Proposal.objects.select_related("provider__provider_profile"),
                pk=pk,
                request__client=request.user,
            )
            service_request = get_object_or_404(
                ServiceRequest.objects.select_for_update(),
                pk=proposal.request_id,
                client=request.user,
            )
            if (
                service_request.status != ServiceRequest.Status.OPEN
                or proposal.status != Proposal.Status.PENDING
            ):
                return Response(
                    {"detail": "Cette proposition ne peut plus être acceptée."},
                    status=status.HTTP_409_CONFLICT,
                )

            proposal.status = Proposal.Status.ACCEPTED
            proposal.save(update_fields=["status"])
            service_request.status = ServiceRequest.Status.ACCEPTED
            service_request.save(update_fields=["status"])
            service_request.proposals.filter(status=Proposal.Status.PENDING).exclude(
                pk=proposal.pk
            ).update(status=Proposal.Status.REJECTED)
            Conversation.objects.create(
                request=service_request,
                client=request.user,
                provider=proposal.provider,
            )

        return Response(ProposalSerializer(proposal).data)
