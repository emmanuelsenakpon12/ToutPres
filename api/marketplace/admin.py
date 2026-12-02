from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Category, OneTimeCode, ProviderProfile, User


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
