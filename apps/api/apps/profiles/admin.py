from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.views.decorators.http import require_safe

from .models import (
    ContentReport,
    IntroductionTemplate,
    ListingService,
    Profile,
    ProfilePhoto,
    ProfileVideo,
)
from .photos import serve_photo
from .videos import serve_video


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Profile)
class ProfileAdmin(ReadOnlyAdmin):
    actions = ("record_adult_age", "record_identity", "approve_review", "reject_review")
    list_display = (
        "display_name",
        "city",
        "area",
        "gender",
        "show_age",
        "moderation_status",
        "paused",
    )
    list_filter = ("moderation_status", "gender", "show_age", "paused")
    readonly_fields = (
        "owner",
        "display_name",
        "introduction",
        "introduction_template",
        "city",
        "area",
        "gender",
        "contact_phone",
        "declared_age",
        "orientation",
        "ethnicity",
        "share_demographics",
        "languages",
        "interests",
        "availability",
        "additional_cities",
        "nearby_areas",
        "services",
        "meeting_preferences",
        "show_age",
        "age_verified_at",
        "identity_verified_at",
        "publication_consent",
        "paused",
        "moderation_status",
    )

    def has_change_permission(self, request, obj=None):
        user = request.user
        return user.is_active and user.is_staff and user.is_superuser

    def save_model(self, request, obj, form, change):
        obj.save(update_fields=["verified_birth_date", "updated_at"])

    @admin.action(permissions=["change"], description="Record confirmed adult age")
    def record_adult_age(self, request, queryset):
        self._record(
            request,
            queryset.filter(age_verified_at__isnull=True),
            "age_verified_at",
            timezone.now(),
            "Recorded confirmed adult age",
        )

    @admin.action(permissions=["change"], description="Record confirmed identity")
    def record_identity(self, request, queryset):
        self._record(
            request,
            queryset.filter(identity_verified_at__isnull=True),
            "identity_verified_at",
            timezone.now(),
            "Recorded confirmed identity",
        )

    @admin.action(permissions=["change"], description="Approve pending profile review")
    def approve_review(self, request, queryset):
        self._review(request, queryset, Profile.Moderation.APPROVED)

    @admin.action(permissions=["change"], description="Reject pending profile review")
    def reject_review(self, request, queryset):
        self._review(request, queryset, Profile.Moderation.REJECTED)

    def _review(self, request, queryset, decision):
        self._record(
            request,
            queryset.filter(moderation_status=Profile.Moderation.PENDING),
            "moderation_status",
            decision,
            f"Profile content review: {decision.label}",
        )

    @transaction.atomic
    def _record(self, request, queryset, field, value, message):
        if not self.has_change_permission(request):
            raise PermissionDenied
        count = 0
        for profile in queryset.select_related(None).select_for_update().order_by("pk"):
            setattr(profile, field, value)
            profile.save(update_fields=[field, "updated_at"])
            self.log_change(request, profile, message)
            count += 1
        self.message_user(request, f"{message}. Updated {count} profile(s).")


@admin.register(ContentReport)
class ReportAdmin(ReadOnlyAdmin):
    list_display = ("profile", "reason", "created_at")


@admin.register(ProfileVideo)
class ProfileVideoAdmin(admin.ModelAdmin):
    list_display = ("title", "profile", "status", "created_at")
    list_filter = ("status",)
    readonly_fields = ("profile", "title", "consented_at", "created_at", "preview")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("data").select_related("profile")

    def has_add_permission(self, request):
        return False

    @admin.display(description="Video for review")
    def preview(self, obj):
        url = reverse("admin:profile-video-preview", args=[obj.pk])
        return format_html(
            '<video controls preload="none" width="420" src="{}"></video>', url
        )

    def get_urls(self):
        return [
            path(
                "<uuid:pk>/preview/",
                self.admin_site.admin_view(require_safe(self.preview_file)),
                name="profile-video-preview",
            ),
            *super().get_urls(),
        ]

    def preview_file(self, request, pk):
        return serve_video(request, get_object_or_404(ProfileVideo, pk=pk))


@admin.register(ProfilePhoto)
class ProfilePhotoAdmin(admin.ModelAdmin):
    list_display = ("profile", "kind", "status", "created_at")
    list_filter = ("status", "kind")
    readonly_fields = ("profile", "kind", "consented_at", "created_at", "preview")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("data").select_related("profile")

    def has_add_permission(self, request):
        return False

    @admin.display(description="Photo for review")
    def preview(self, obj):
        url = reverse("admin:profile-photo-preview", args=[obj.pk])
        return format_html('<img width="320" src="{}" alt="Submitted photo">', url)

    def get_urls(self):
        return [
            path(
                "<uuid:pk>/preview/",
                self.admin_site.admin_view(require_safe(self.preview_file)),
                name="profile-photo-preview",
            ),
            *super().get_urls(),
        ]

    def preview_file(self, request, pk):
        photo = get_object_or_404(ProfilePhoto, pk=pk)
        if not self.has_view_or_change_permission(request, photo):
            raise PermissionDenied
        return serve_photo(request, photo)


@admin.register(ListingService)
class ListingServiceAdmin(admin.ModelAdmin):
    list_display = ("name", "active")
    list_filter = ("active",)
    search_fields = ("name",)
    readonly_fields = ("submitted_by",)


@admin.register(IntroductionTemplate)
class IntroductionTemplateAdmin(admin.ModelAdmin):
    fields = ("text",)

    def has_add_permission(self, request):
        return not IntroductionTemplate.objects.exists() and super().has_add_permission(
            request
        )

    def has_delete_permission(self, request, obj=None):
        return False
