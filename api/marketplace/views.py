import json
import uuid

from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import notifications
from .finance import (
    cancel_order,
    confirm_service,
    contest_no_show,
    create_order_for_accepted_proposal,
    create_payment_attempt,
    issue_start_code,
    open_dispute,
    process_payment_webhook,
    record_mock_payout_result,
    record_security_event,
    resolve_dispute,
    start_order,
    verify_webhook_signature,
)
from .models import (
    Category,
    Conversation,
    ConversationReadState,
    Message,
    OneTimeCode,
    Order,
    PaymentAttempt,
    PrivacyRequest,
    Proposal,
    ProviderProfile,
    Review,
    ServiceRequest,
    User,
    UserReport,
)
from .serializers import (
    CategorySerializer,
    ConversationSerializer,
    DisputeCreateResponseSerializer,
    DisputeCreateSerializer,
    DisputeResolutionResponseSerializer,
    DisputeResolutionSerializer,
    MessageSerializer,
    MockPayoutResponseSerializer,
    MockPayoutResultSerializer,
    OrderAcceptanceSerializer,
    OrderConfirmationResponseSerializer,
    OrderSerializer,
    PaymentAttemptResponseSerializer,
    PaymentSimulationResponseSerializer,
    PaymentWebhookResponseSerializer,
    PaymentWebhookSerializer,
    PrivacyDeletionSerializer,
    PrivacyResponseSerializer,
    ProposalSerializer,
    ProviderDetailSerializer,
    ProviderProfileSerializer,
    ProviderSearchSerializer,
    RegisterSerializer,
    ReviewCreateSerializer,
    ReviewSerializer,
    ServiceRequestSerializer,
    StartCodeResponseSerializer,
    StartOrderSerializer,
    UserReportSerializer,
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

    @extend_schema(responses=UserSerializer)
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class CategoryListView(generics.ListAPIView):
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]
    queryset = Category.objects.filter(is_active=True)


class ProviderDetailView(generics.RetrieveAPIView):
    serializer_class = ProviderDetailSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return ProviderProfile.objects.filter(
            verification_status=ProviderProfile.VerificationStatus.VERIFIED
        ).prefetch_related("categories")


class ProviderSearchView(generics.ListAPIView):
    serializer_class = ProviderSearchSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = (
            ProviderProfile.objects.filter(
                verification_status=ProviderProfile.VerificationStatus.VERIFIED
            )
            .prefetch_related("categories")
            .annotate(
                rating_average=Avg("user__received_reviews__rating"),
                rating_count=Count("user__received_reviews", distinct=True),
            )
        )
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

    def perform_create(self, serializer):
        serializer.save()
        notifications.notify(
            self.service_request.client,
            kind=notifications.Kind.PROPOSAL_RECEIVED,
            title="Nouvelle proposition",
            body="Un prestataire a répondu à votre demande.",
        )


class AcceptProposalView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses={200: OrderAcceptanceSerializer})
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
            order = create_order_for_accepted_proposal(proposal)
            notifications.notify(
                proposal.provider,
                kind=notifications.Kind.PROPOSAL_ACCEPTED,
                title="Proposition acceptée",
                body="Le client a accepté votre proposition. Ouvrez la conversation.",
            )

        return Response(
            {
                "proposal": ProposalSerializer(proposal).data,
                "order": OrderSerializer(order).data,
            }
        )


class ConversationListView(generics.ListAPIView):
    serializer_class = ConversationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return (
            Conversation.objects.filter(Q(client=user) | Q(provider=user))
            .select_related("request", "client", "provider", "provider__provider_profile")
            .order_by("-created_at")
        )


class ConversationMessagesView(generics.ListCreateAPIView):
    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_conversation(self):
        user = self.request.user
        return get_object_or_404(
            Conversation.objects.filter(Q(client=user) | Q(provider=user)),
            pk=self.kwargs["conversation_id"],
        )

    def get_queryset(self):
        self.conversation = self.get_conversation()
        return self.conversation.messages.select_related(
            "sender", "sender__provider_profile"
        ).order_by("created_at", "pk")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if not hasattr(self, "conversation"):
            self.conversation = self.get_conversation()
        context["conversation"] = self.conversation
        return context

    def create(self, request, *args, **kwargs):
        self.conversation = self.get_conversation()
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save()
        conversation = self.conversation
        recipient = (
            conversation.provider
            if self.request.user.pk == conversation.client_id
            else conversation.client
        )
        if not notifications.recipient_has_active_screen(recipient, conversation):
            notifications.notify(
                recipient,
                kind=notifications.Kind.MESSAGE_RECEIVED,
                title="Nouveau message",
                body="Vous avez reçu un message sur ToutPrès.",
            )


class ConversationSeenView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request, conversation_id):
        user = request.user
        conversation = get_object_or_404(
            Conversation.objects.filter(Q(client=user) | Q(provider=user)),
            pk=conversation_id,
        )
        ConversationReadState.objects.update_or_create(
            conversation=conversation,
            user=user,
            defaults={"last_seen_at": timezone.now()},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrderListView(generics.ListAPIView):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return (
            Order.objects.filter(Q(client=user) | Q(provider=user))
            .select_related("request")
            .prefetch_related("ledger_transactions__entries")
        )


class OrderPaymentAttemptView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses={201: PaymentAttemptResponseSerializer})
    def post(self, request, pk):
        if not settings.DEBUG or settings.PAYMENT_BACKEND != "mock":
            return Response(
                {"detail": "Le paiement simulé est disponible uniquement en développement."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        order = get_object_or_404(Order, pk=pk, client=request.user)
        attempt = create_payment_attempt(order.pk)
        return Response(
            {
                "id": str(attempt.pk),
                "status": attempt.status,
                "amount_xof": attempt.amount_xof,
                "expires_at": attempt.expires_at,
                "checkout_url": f"mock://payment/{attempt.checkout_token}",
            },
            status=status.HTTP_201_CREATED,
        )


class MockPaymentSuccessView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses={200: PaymentSimulationResponseSerializer})
    def post(self, request, pk):
        if not settings.DEBUG or settings.PAYMENT_BACKEND != "mock":
            return Response(status=status.HTTP_404_NOT_FOUND)
        attempt = get_object_or_404(
            PaymentAttempt,
            pk=pk,
            order__client=request.user,
            order__status=Order.Status.AWAITING_PAYMENT,
        )
        raw_body = json.dumps(
            {
                "event_id": f"mock:{attempt.provider_reference}",
                "provider_reference": str(attempt.provider_reference),
                "amount_xof": attempt.amount_xof,
            },
            separators=(",", ":"),
        ).encode("utf-8")
        process_payment_webhook(
            event_id=f"mock:{attempt.provider_reference}",
            provider_reference=attempt.provider_reference,
            amount_xof=attempt.amount_xof,
            raw_body=raw_body,
        )
        return Response({"status": Order.Status.PAID_HELD})


class PaymentWebhookView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        request=PaymentWebhookSerializer,
        responses={200: PaymentWebhookResponseSerializer},
    )
    def post(self, request):
        if settings.PAYMENT_BACKEND != "mock" or not settings.DEBUG:
            return Response(
                {"detail": "Aucun fournisseur de paiement réel n'est activé."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if not verify_webhook_signature(
            request.body,
            request.headers.get("X-ToutPres-Signature", ""),
        ):
            record_security_event("webhook_signature_invalid")
            return Response(
                {"detail": "Signature de notification invalide."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        serializer = PaymentWebhookSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        processed = process_payment_webhook(
            **serializer.validated_data,
            raw_body=request.body,
        )
        return Response({"processed": processed})


class OrderConfirmationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses={200: OrderConfirmationResponseSerializer})
    def post(self, request, pk):
        order = get_object_or_404(
            Order.objects.filter(Q(client=request.user) | Q(provider=request.user)),
            pk=pk,
        )
        order, released = confirm_service(order.pk, request.user)
        return Response(
            {"order": OrderSerializer(order).data, "released": released},
        )


class OrderCancellationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses={200: OrderSerializer})
    def post(self, request, pk):
        order = get_object_or_404(
            Order.objects.filter(Q(client=request.user) | Q(provider=request.user)),
            pk=pk,
        )
        order = cancel_order(order.pk, request.user)
        return Response(OrderSerializer(order).data)


class OrderDisputeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        request=DisputeCreateSerializer,
        responses={201: DisputeCreateResponseSerializer},
    )
    def post(self, request, pk):
        order = get_object_or_404(
            Order.objects.filter(Q(client=request.user) | Q(provider=request.user)),
            pk=pk,
        )
        serializer = DisputeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dispute = open_dispute(order.pk, request.user, serializer.validated_data["reason"])
        return Response(
            {"id": dispute.pk, "status": dispute.status},
            status=status.HTTP_201_CREATED,
        )


class DisputeResolutionView(APIView):
    permission_classes = [permissions.IsAdminUser]

    @extend_schema(
        request=DisputeResolutionSerializer,
        responses={200: DisputeResolutionResponseSerializer},
    )
    def post(self, request, pk):
        serializer = DisputeResolutionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dispute = resolve_dispute(
            dispute_id=pk,
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(
            {
                "id": dispute.pk,
                "status": dispute.status,
                "resolution": dispute.resolution,
                "order_status": dispute.order.status,
            }
        )


class MockPayoutResultView(APIView):
    permission_classes = [permissions.IsAdminUser]

    @extend_schema(
        request=MockPayoutResultSerializer,
        responses={200: MockPayoutResponseSerializer},
    )
    def post(self, request, pk):
        if not settings.DEBUG or settings.PAYMENT_BACKEND != "mock":
            return Response(
                {"detail": "Le reversement simulé est disponible uniquement en développement."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        serializer = MockPayoutResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payout = record_mock_payout_result(
            payout_id=pk,
            actor=request.user,
            succeeded=serializer.validated_data["succeeded"],
            error=serializer.validated_data.get("error", ""),
        )
        return Response({"id": payout.pk, "status": payout.status, "attempts": payout.attempts})


class ProviderProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_profile(self, user):
        if user.role != User.Role.PROVIDER:
            return None
        return get_object_or_404(ProviderProfile, user=user)

    @extend_schema(responses=ProviderProfileSerializer)
    def get(self, request):
        profile = self.get_profile(request.user)
        if profile is None:
            return Response(
                {"detail": "Cette fonction est réservée aux prestataires."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(ProviderProfileSerializer(profile).data)

    @extend_schema(
        request=ProviderProfileSerializer,
        responses=ProviderProfileSerializer,
    )
    def patch(self, request):
        profile = self.get_profile(request.user)
        if profile is None:
            return Response(
                {"detail": "Cette fonction est réservée aux prestataires."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = ProviderProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class OrderReviewsView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_order(self, *, lock=False):
        queryset = Order.objects
        if lock:
            queryset = queryset.select_for_update()
        return get_object_or_404(
            queryset.filter(Q(client=self.request.user) | Q(provider=self.request.user)),
            pk=self.kwargs["pk"],
        )

    def get_queryset(self):
        self.order = self.get_order()
        return self.order.reviews.select_related("author", "author__provider_profile")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ReviewCreateSerializer
        return ReviewSerializer

    def create(self, request, *args, **kwargs):
        with transaction.atomic():
            order = self.get_order(lock=True)
            if order.status != Order.Status.PAYOUT_SENT:
                return Response(
                    {"detail": "Un avis est possible après le reversement des fonds."},
                    status=status.HTTP_409_CONFLICT,
                )
            if order.reviews.filter(author=request.user).exists():
                return Response(
                    {"detail": "Vous avez déjà laissé un avis pour cette commande."},
                    status=status.HTTP_409_CONFLICT,
                )
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            recipient = order.provider if request.user.pk == order.client_id else order.client
            review = Review.objects.create(
                order=order,
                author=request.user,
                recipient=recipient,
                **serializer.validated_data,
            )
        return Response(
            ReviewSerializer(review, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class UserReportListCreateView(generics.ListCreateAPIView):
    serializer_class = UserReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return UserReport.objects.filter(reporter=self.request.user).select_related(
            "reported_user",
            "service_request",
        )


class ProfileExportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        responses={
            200: OpenApiResponse(description="Export JSON des données personnelles du compte.")
        }
    )
    def get(self, request):
        user = request.user
        PrivacyRequest.objects.create(user=user, kind=PrivacyRequest.Kind.EXPORT)
        service_requests = list(
            ServiceRequest.objects.filter(client=user).select_related("category")
        )
        orders = list(
            Order.objects.filter(Q(client=user) | Q(provider=user)).select_related("request")
        )
        conversations = Conversation.objects.filter(
            Q(client=user) | Q(provider=user)
        ).prefetch_related(
            "messages",
        )
        return Response(
            {
                "profile": {
                    "id": user.pk,
                    "phone_number": user.phone_number,
                    "role": user.role,
                    "is_phone_verified": user.is_phone_verified,
                },
                "service_requests": [
                    {
                        "id": str(item.pk),
                        "category": item.category.name,
                        "title": item.title,
                        "description": item.description,
                        "public_area": item.public_area,
                        "location": (
                            {"longitude": item.location.x, "latitude": item.location.y}
                            if item.location
                            else None
                        ),
                        "status": item.status,
                        "created_at": item.created_at.isoformat(),
                    }
                    for item in service_requests
                ],
                "proposals": [
                    {
                        "id": item.pk,
                        "request_id": str(item.request_id),
                        "message": item.message,
                        "price_xof": item.price_xof,
                        "status": item.status,
                    }
                    for item in Proposal.objects.filter(provider=user)
                ],
                "orders": [
                    {
                        "id": str(item.pk),
                        "request_title": item.request.title,
                        "amount_xof": item.amount_xof,
                        "commission_xof": item.commission_xof,
                        "held_balance_xof": OrderSerializer(item).data["held_balance_xof"],
                        "status": item.status,
                        "created_at": item.created_at.isoformat(),
                    }
                    for item in orders
                ],
                "conversations": [
                    {
                        "id": conversation.pk,
                        "request_id": str(conversation.request_id),
                        "messages": [
                            {
                                "sender": message.sender_id,
                                "body": message.body,
                                "kind": message.kind,
                                "created_at": message.created_at.isoformat(),
                            }
                            for message in conversation.messages.all()
                        ],
                    }
                    for conversation in conversations
                ],
                "reviews": list(
                    Review.objects.filter(author=user).values(
                        "order_id",
                        "rating",
                        "comment",
                        "created_at",
                    )
                ),
                "reports": list(
                    UserReport.objects.filter(reporter=user).values(
                        "reported_user_id",
                        "service_request_id",
                        "reason",
                        "details",
                        "created_at",
                    )
                ),
            }
        )


class ProfileDeletionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        request=PrivacyDeletionSerializer,
        responses={200: PrivacyResponseSerializer},
    )
    def post(self, request):
        serializer = PrivacyDeletionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=request.user.pk)
            deletion_request = PrivacyRequest.objects.create(
                user=user,
                kind=PrivacyRequest.Kind.DELETION,
            )
            old_phone = user.phone_number
            OneTimeCode.objects.filter(phone_number=old_phone).delete()
            Message.objects.filter(sender=user).update(
                sender=None,
                body="Message supprimé à la demande de l’utilisateur.",
            )
            Proposal.objects.filter(provider=user).update(
                message="Proposition anonymisée à la demande de l’utilisateur."
            )
            ServiceRequest.objects.filter(client=user).update(
                title="Demande supprimée",
                description="Données personnelles supprimées à la demande de l’utilisateur.",
                location=None,
                public_area="Données supprimées",
            )
            Review.objects.filter(author=user).update(comment="")
            UserReport.objects.filter(reporter=user).update(details="")
            ProviderProfile.objects.filter(user=user).delete()
            user.phone_number = f"del{uuid.uuid4().hex[:9]}"
            user.first_name = ""
            user.last_name = ""
            user.email = ""
            user.is_active = False
            user.is_phone_verified = False
            user.save(
                update_fields=[
                    "phone_number",
                    "first_name",
                    "last_name",
                    "email",
                    "is_active",
                    "is_phone_verified",
                ]
            )
            deletion_request.status = PrivacyRequest.Status.COMPLETED
            deletion_request.save(update_fields=["status"])
        return Response(
            {"detail": "Votre compte a été désactivé et vos données personnelles anonymisées."},
            status=status.HTTP_200_OK,
        )


class OrderStartCodeView(APIView):
    """Le client génère et affiche un code de démarrage (affiché une seule fois)."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses={201: StartCodeResponseSerializer})
    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk, client=request.user)
        code = issue_start_code(order_id=order.pk, actor=request.user)
        return Response({"start_code": code}, status=status.HTTP_201_CREATED)


class OrderStartView(APIView):
    """Le prestataire saisit le code communiqué par le client."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=StartOrderSerializer, responses={200: OrderSerializer})
    def post(self, request, pk):
        serializer = StartOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        get_object_or_404(Order, pk=pk, provider=request.user)
        order = start_order(
            order_id=pk,
            actor=request.user,
            code=serializer.validated_data["code"],
            latitude=serializer.validated_data.get("latitude"),
            longitude=serializer.validated_data.get("longitude"),
        )
        return Response(OrderSerializer(order).data)


class OrderNoShowContestView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        request=DisputeCreateSerializer, responses={201: DisputeCreateResponseSerializer}
    )
    def post(self, request, pk):
        serializer = DisputeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        get_object_or_404(Order, pk=pk, provider=request.user)
        dispute = contest_no_show(
            order_id=pk,
            actor=request.user,
            reason=serializer.validated_data["reason"],
        )
        return Response({"dispute_id": dispute.pk}, status=status.HTTP_201_CREATED)
