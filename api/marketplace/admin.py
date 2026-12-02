from django import forms
from django.conf import settings
from django.contrib import admin
from django.contrib.admin.helpers import ActionForm
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.core.exceptions import ValidationError

from .finance import (
    FinancialConflict,
    record_mock_payout_result,
    resolve_dispute,
    unlock_start_code,
)
from .models import (
    Category,
    Dispute,
    FinancialAuditEvent,
    LedgerEntry,
    LedgerTransaction,
    Message,
    NotificationEvent,
    OneTimeCode,
    OpsAlert,
    Order,
    PaymentAttempt,
    PaymentWebhookEvent,
    Payout,
    PrivacyRequest,
    ProviderProfile,
    ProviderSubscription,
    Refund,
    Review,
    User,
    UserReport,
)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("phone_number",)
    list_display = ("phone_number", "role", "is_phone_verified", "is_active", "is_staff")
    list_filter = ("role", "is_phone_verified", "is_active", "is_staff")
    search_fields = ("phone_number",)
    fieldsets = (
        (None, {"fields": ("phone_number", "password")}),
        ("Profil", {"fields": ("role", "is_phone_verified")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("phone_number", "role", "password1", "password2"),
            },
        ),
    )
    filter_horizontal = ("groups", "user_permissions")


@admin.register(ProviderProfile)
class ProviderProfileAdmin(admin.ModelAdmin):
    list_display = ("display_name", "user", "verification_status", "public_area")
    list_filter = ("verification_status",)
    search_fields = ("display_name", "user__phone_number")
    actions = ("mark_verified", "mark_suspended")

    @admin.action(description="Valider les prestataires sélectionnés")
    def mark_verified(self, request, queryset):
        queryset.update(verification_status=ProviderProfile.VerificationStatus.VERIFIED)

    @admin.action(description="Suspendre les prestataires sélectionnés")
    def mark_suspended(self, request, queryset):
        queryset.update(verification_status=ProviderProfile.VerificationStatus.SUSPENDED)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "display_order")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(OneTimeCode)
class OneTimeCodeAdmin(admin.ModelAdmin):
    list_display = ("phone_number", "purpose", "attempts", "expires_at", "consumed_at")
    search_fields = ("phone_number",)
    readonly_fields = ("phone_number", "code_hash", "created_at", "expires_at", "consumed_at")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "sender", "created_at")
    search_fields = ("body", "sender__phone_number")
    readonly_fields = ("conversation", "sender", "body", "created_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class OrderActionForm(ActionForm):
    reason = forms.CharField(required=False, max_length=500, label="Motif (déblocage)")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    action_form = OrderActionForm
    list_display = ("id", "request", "client", "provider", "amount_xof", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("id", "client__phone_number", "provider__phone_number", "request__title")
    actions = ["unlock_start_code_action"]
    readonly_fields = (
        "request",
        "proposal",
        "client",
        "provider",
        "amount_xof",
        "commission_xof",
        "status",
        "paid_at",
        "scheduled_for",
        "started_at",
        "start_code_failures",
        "start_code_locked_at",
        "no_show_contest_deadline",
        "no_show_contested_at",
        "service_confirmation_requested_at",
        "service_confirmed_at",
        "created_at",
        "updated_at",
    )
    exclude = ("start_code_hash", "start_approx_location")

    @admin.action(description="Débloquer la saisie du code de démarrage (motif requis)")
    def unlock_start_code_action(self, request, queryset):
        reason = request.POST.get("reason", "").strip()
        if not reason:
            self.message_user(
                request,
                "Ajoutez un motif dans le champ « reason » du formulaire d'action.",
                level="error",
            )
            return
        for order in queryset:
            try:
                unlock_start_code(order_id=order.pk, actor=request.user, reason=reason)
            except FinancialConflict:
                self.message_user(request, f"Commande {order.pk} : aucun blocage à lever.")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "opened_by", "status", "resolution", "created_at")
    list_filter = ("status", "resolution", "created_at")
    search_fields = ("order__id", "opened_by__phone_number", "reason")
    readonly_fields = ("order", "opened_by", "reason", "created_at", "resolved_at", "resolved_by")
    fields = (
        "order",
        "opened_by",
        "reason",
        "status",
        "resolution",
        "refund_xof",
        "resolution_reason",
        "resolved_by",
        "created_at",
        "resolved_at",
    )

    def save_model(self, request, obj, form, change):
        if change and obj.status == Dispute.Status.RESOLVED:
            if "status" not in form.changed_data:
                super().save_model(request, obj, form, change)
                return
            if not obj.resolution or not obj.resolution_reason:
                raise ValidationError("Choisissez une décision et indiquez son motif.")
            resolve_dispute(
                dispute_id=obj.pk,
                actor=request.user,
                resolution=obj.resolution,
                reason=obj.resolution_reason,
                refund_xof=obj.refund_xof,
            )
            return
        super().save_model(request, obj, form, change)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Payout)
class PayoutAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "amount_xof", "status", "attempts", "updated_at")
    list_filter = ("status", "updated_at")
    search_fields = ("order__id", "provider_reference", "order__provider__phone_number")
    readonly_fields = (
        "order",
        "amount_xof",
        "status",
        "attempts",
        "provider_reference",
        "last_error",
        "created_at",
        "updated_at",
    )
    actions = ("simulate_payout_success", "simulate_payout_failure")

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not settings.DEBUG or settings.PAYMENT_BACKEND != "mock":
            actions.pop("simulate_payout_success", None)
            actions.pop("simulate_payout_failure", None)
        return actions

    @admin.action(description="Simuler un reversement réussi")
    def simulate_payout_success(self, request, queryset):
        for payout in queryset:
            record_mock_payout_result(
                payout_id=payout.pk,
                actor=request.user,
                succeeded=True,
            )

    @admin.action(description="Simuler un échec de reversement")
    def simulate_payout_failure(self, request, queryset):
        for payout in queryset:
            record_mock_payout_result(
                payout_id=payout.pk,
                actor=request.user,
                succeeded=False,
                error="Échec simulé depuis l'administration.",
            )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnlyFinanceAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.method in ("GET", "HEAD")

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(LedgerEntry, ReadOnlyFinanceAdmin)
admin.site.register(LedgerTransaction, ReadOnlyFinanceAdmin)
admin.site.register(PaymentAttempt, ReadOnlyFinanceAdmin)
admin.site.register(PaymentWebhookEvent, ReadOnlyFinanceAdmin)
admin.site.register(Refund, ReadOnlyFinanceAdmin)


@admin.register(ProviderSubscription)
class ProviderSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("provider", "status", "monthly_price_xof", "starts_at", "ends_at")
    list_filter = ("status",)
    search_fields = ("provider__phone_number",)
    fields = ("provider", "status", "monthly_price_xof", "starts_at", "ends_at")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Review)
class ReviewAdmin(ReadOnlyFinanceAdmin):
    list_display = ("order", "author", "recipient", "rating", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("author__phone_number", "recipient__phone_number", "comment")


@admin.register(PrivacyRequest)
class PrivacyRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "kind", "status", "created_at")
    list_filter = ("kind", "status", "created_at")
    search_fields = ("user__phone_number",)
    readonly_fields = ("user", "kind", "created_at")


@admin.register(UserReport)
class UserReportAdmin(admin.ModelAdmin):
    list_display = ("id", "reporter", "reported_user", "service_request", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("reporter__phone_number", "reported_user__phone_number", "reason", "details")
    readonly_fields = (
        "reporter",
        "reported_user",
        "service_request",
        "reason",
        "details",
        "created_at",
    )


@admin.register(FinancialAuditEvent)
class FinancialAuditEventAdmin(ReadOnlyFinanceAdmin):
    list_display = ("created_at", "action", "order", "actor")
    list_filter = ("action", "created_at")
    search_fields = ("action", "order__id")


@admin.register(OpsAlert)
class OpsAlertAdmin(admin.ModelAdmin):
    list_display = ("created_at", "kind", "order", "acknowledged_at")
    list_filter = ("kind", "acknowledged_at")
    readonly_fields = ("kind", "order", "message", "created_at")
    exclude = ("acknowledged_by",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if obj.acknowledged_at and obj.acknowledged_by_id is None:
            obj.acknowledged_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(NotificationEvent)
class NotificationEventAdmin(ReadOnlyFinanceAdmin):
    list_display = ("created_at", "kind", "recipient", "push_delivered_at", "sms_sent_at")
    list_filter = ("kind", "created_at")
