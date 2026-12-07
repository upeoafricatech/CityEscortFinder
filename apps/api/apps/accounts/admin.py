from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group

from config.owner_sheet import OwnerSheetAdmin

from .models import ListingOnboarding, User


@admin.register(User)
class AccountAdmin(OwnerSheetAdmin, UserAdmin):
    add_form_template = OwnerSheetAdmin.change_form_template
    sheet_title = "Accounts"
    record_name = "account"
    ordering = ("email",)
    list_display = ("email", "email_verified_at", "is_staff", "is_active")
    column_labels = {
        "email_verified_at": "Email verified",
        "is_staff": "Staff",
        "is_active": "Active",
    }
    list_filter = ()
    filter_horizontal = ()

    def get_queryset(self, request):
        return super().get_queryset(request).filter(trashed_at__isnull=True)

    def has_delete_permission(self, request, obj=None):
        return False

    search_fields = ("email",)
    readonly_fields = (
        "email_verified_at",
        "adult_policy_acknowledged_at",
        "terms_accepted_at",
    )
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            None,
            {
                "fields": (
                    "email_verified_at",
                    "adult_policy_acknowledged_at",
                    "terms_accepted_at",
                    "is_active",
                )
            },
        ),
    )
    add_fieldsets = (
        (None, {"fields": ("email", "password1", "password2")}),
        (None, {"fields": ("is_active",)}),
    )


@admin.register(ListingOnboarding)
class ListingOnboardingAdmin(OwnerSheetAdmin, admin.ModelAdmin):
    sheet_title = "Onboarding"
    record_name = "onboarding record"
    list_display = (
        "owner",
        "kind",
        "step",
        "agency_name",
        "agency_city",
        "agency_consent",
    )
    column_labels = {
        "owner": "Account",
        "agency_name": "Agency",
        "agency_city": "City",
        "agency_consent": "Consent",
    }
    list_display_links = None
    list_select_related = ("owner", "agency_city__region__country")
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


admin.site.unregister(Group)


@admin.register(Group)
class PermissionGroupAdmin(OwnerSheetAdmin, GroupAdmin):
    sheet_title = "Permissions"
    record_name = "group"
    list_display = ("name",)
    fields = ("name",)
    filter_horizontal = ()
