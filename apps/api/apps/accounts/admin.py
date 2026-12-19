from urllib.parse import urlencode
from uuid import UUID

from django import forms
from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group
from django.http import Http404
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from config.owner_sheet import OwnerSheetAdmin

from .models import ListingOnboarding, User
from .roles import STAFF_IDENTITIES


class MemberEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("email", "is_active")
        labels = {"is_active": "Allow sign-in"}
        help_texts = {"is_active": "Turning this off ends the member’s access."}

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("An account already uses this email.")
        return email


@admin.register(User)
class AccountAdmin(OwnerSheetAdmin, UserAdmin):
    form = MemberEditForm
    change_form_template = "admin/member_change_form.html"
    add_form_template = OwnerSheetAdmin.change_form_template
    sheet_title = "Accounts"
    record_name = "account"
    ordering = ("email",)
    list_display = ("email", "signup_method", "verified", "last_sign_in", "is_active")
    list_filter = ()
    filter_horizontal = ()

    def get_queryset(self, request):
        return super().get_queryset(request).exclude(STAFF_IDENTITIES).filter(trashed_at__isnull=True)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        # Old console links to staff accounts now open that administrator in the staff directory.
        if request.method == "GET":
            try:
                staff_id = UUID(object_id)
            except ValueError:
                staff_id = None
            email = User.objects.filter(STAFF_IDENTITIES, pk=staff_id).values_list("email", flat=True).first()
            if email:
                return redirect(reverse("admin:staff-directory") + "?" + urlencode({"q": email}))
        return super().change_view(request, object_id, form_url, extra_context)

    @admin.display(description="Signed up with")
    def signup_method(self, obj):
        return render_to_string("admin/member_signup_icon.html", {"method": obj.signup_method})

    @admin.display(boolean=True, ordering="email_verified_at", description="Email verified")
    def verified(self, obj):
        return obj.email_verified_at is not None

    @admin.display(ordering="last_login", description="Last signed in")
    def last_sign_in(self, obj):
        if obj.last_login:
            return timezone.localtime(obj.last_login).strftime("%d %b %Y · %H:%M %Z")
        return "Never signed in"

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        return (*fields, "email") if obj and obj.google_subject else fields

    def user_change_password(self, request, id, form_url=""):
        member = self.get_object(request, id)
        if member and member.google_subject and not member.has_usable_password():
            raise Http404
        return super().user_change_password(request, id, form_url)

    def save_model(self, request, obj, form, change):
        if not change:
            return super().save_model(request, obj, form, change)
        fields = set(form.changed_data)
        if "email" in fields and obj.email == form.initial["email"]:
            fields.discard("email")
        if "email" in fields:
            obj.email_verified_at = None
            fields.add("email_verified_at")
        if fields.intersection({"is_active", "email"}):
            obj.sessions_revoked_at = timezone.now()
            fields.add("sessions_revoked_at")
        if fields:
            obj.save(update_fields=fields)

    def has_delete_permission(self, request, obj=None):
        return False

    search_fields = ("email",)
    fieldsets = ((None, {"fields": ("email", "is_active")}),)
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
