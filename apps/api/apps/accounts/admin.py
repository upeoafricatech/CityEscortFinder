from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import ListingOnboarding, User


@admin.register(User)
class AccountAdmin(UserAdmin):
    ordering = ("email",)
    list_display = ("email", "email_verified_at", "is_staff", "is_active")
    search_fields = ("email",)
    readonly_fields = (
        "email_verified_at",
        "adult_policy_acknowledged_at",
        "terms_accepted_at",
        "last_login",
        "date_joined",
    )
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Status",
            {
                "fields": (
                    "email_verified_at",
                    "adult_policy_acknowledged_at",
                    "terms_accepted_at",
                    "is_active",
                )
            },
        ),
        (
            "Permissions",
            {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Activity", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = ((None, {"fields": ("email", "password1", "password2")}),)


@admin.register(ListingOnboarding)
class ListingOnboardingAdmin(admin.ModelAdmin):
    list_display = (
        "owner",
        "kind",
        "step",
        "agency_name",
        "agency_city",
        "agency_consent",
    )
    list_filter = ("kind", "agency_consent")
    search_fields = ("owner__email", "agency_name")
    readonly_fields = (
        "owner",
        "kind",
        "step",
        "agency_name",
        "agency_description",
        "country",
        "agency_contact_phone",
        "agency_website",
        "agency_city",
        "agency_area",
        "agency_consent",
        "rate",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
