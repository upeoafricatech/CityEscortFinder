from django.contrib import admin
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html
from django.views.decorators.http import require_safe

from .models import ContentReport, Profile, ProfileVideo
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
        "city",
        "area",
        "gender",
        "show_age",
        "age_verified_at",
        "identity_verified_at",
        "publication_consent",
        "paused",
        "moderation_status",
    )

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser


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
