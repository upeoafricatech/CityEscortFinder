from urllib.parse import urlsplit

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db import models, transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from django.views.decorators.http import require_POST, require_safe

from apps.subscriptions.models import MembershipPlan, Subscription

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


def membership_kind(audience, days):
    if audience == MembershipPlan.Audience.ORGANISATION:
        return "Agency"
    if days == 7:
        return "Weekly"
    if days == 15:
        return "15 days"
    if days == 30:
        return "Monthly"
    if days:
        return f"{days} days"
    return "Active"


@admin.register(Profile)
class ProfileAdmin(ReadOnlyAdmin):
    actions = (
        "record_adult_age",
        "record_identity",
        "approve_review",
        "reject_review",
        "pause_listing",
        "resume_listing",
        "suspend_listing",
        "return_to_review",
    )
    list_display = (
        "display_name",
        "membership",
        "city",
        "area",
        "gender",
        "show_age",
        "moderation_status",
        "paused",
        "reports",
        "row_actions",
    )
    change_list_template = "admin/sheet_change_list.html"
    list_filter = (
        ("city", admin.RelatedOnlyFieldListFilter),
        ("area", admin.RelatedOnlyFieldListFilter),
        "gender",
        "show_age",
        "moderation_status",
        "paused",
    )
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

    def get_queryset(self, request):
        now = timezone.now()
        active = Subscription.objects.filter(
            owner_id=models.OuterRef("owner_id"),
            country_id=models.OuterRef("city__region__country_id"),
            status=Subscription.Status.ACTIVE,
            starts_at__lte=now,
            ends_at__gt=now,
        ).order_by("-ends_at")
        return (
            super()
            .get_queryset(request)
            .select_related("city", "area")
            .annotate(
                membership_audience=models.Subquery(active.values("plan__audience")[:1]),
                membership_name=models.Subquery(active.values("plan__name")[:1]),
                membership_term=models.Subquery(active.values("receipt__term_days")[:1]),
                membership_starts=models.Subquery(active.values("starts_at")[:1]),
                membership_ends=models.Subquery(active.values("ends_at")[:1]),
                report_count=models.Count("contentreport", distinct=True),
                impersonation_count=models.Count(
                    "contentreport",
                    filter=models.Q(
                        contentreport__reason=ContentReport.Reason.IMPERSONATION
                    ),
                    distinct=True,
                ),
            )
        )

    def get_urls(self):
        return [
            path(
                "<uuid:pk>/hold/<str:decision>/",
                self.admin_site.admin_view(require_POST(self.hold)),
                name="profile-hold",
            ),
            *super().get_urls(),
        ]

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

    def _scoped(self, queryset):
        return Profile.objects.filter(pk__in=queryset.values("pk"))

    @admin.display(description="Membership", ordering="membership_ends")
    def membership(self, obj):
        if not obj.membership_ends:
            return "None"
        days = obj.membership_term
        if not days and obj.membership_starts:
            days = max(
                1,
                round(
                    (obj.membership_ends - obj.membership_starts).total_seconds()
                    / 86400
                ),
            )
        kind = membership_kind(obj.membership_audience, days)
        if not obj.membership_name:
            return kind
        return format_html("{}<small>{}</small>", kind, obj.membership_name)

    @admin.display(description="Reports", ordering="report_count")
    def reports(self, obj):
        if not obj.report_count:
            return "—"
        url = (
            reverse("admin:profiles_contentreport_changelist")
            + f"?profile__id__exact={obj.pk}"
        )
        label = (
            f"{obj.report_count} · Impersonation"
            if obj.impersonation_count
            else str(obj.report_count)
        )
        return format_html('<a href="{}">{}</a>', url, label)

    @admin.display(description="Actions")
    def row_actions(self, obj):
        buttons = []
        if obj.moderation_status == Profile.Moderation.PENDING:
            buttons.append(self._hold_button(obj, "approve", "Approve"))
            buttons.append(self._hold_button(obj, "reject", "Reject", danger=True))
        if obj.moderation_status == Profile.Moderation.RESTRICTED:
            buttons.append(self._hold_button(obj, "review", "Return to review"))
        else:
            buttons.append(self._hold_button(obj, "suspend", "Suspend", danger=True))
        if obj.paused:
            buttons.append(self._hold_button(obj, "resume", "Resume"))
        else:
            buttons.append(self._hold_button(obj, "pause", "Pause"))
        return format_html(
            '<div class="row-actions">{}</div>',
            format_html_join("", "{}", ((button,) for button in buttons)),
        )

    def _hold_button(self, obj, decision, label, danger=False):
        return format_html(
            '<button type="submit" class="row-hold{}" formaction="{}" formmethod="post">{}</button>',
            " is-danger" if danger else "",
            reverse("admin:profile-hold", args=[obj.pk, decision]),
            label,
        )

    def hold(self, request, pk, decision):
        if not self.has_change_permission(request):
            raise PermissionDenied
        queryset = Profile.objects.filter(pk=pk)
        if not queryset.exists():
            raise PermissionDenied
        handler = {
            "pause": self.pause_listing,
            "resume": self.resume_listing,
            "suspend": self.suspend_listing,
            "review": self.return_to_review,
            "approve": self.approve_review,
            "reject": self.reject_review,
        }.get(decision)
        if handler is None:
            raise PermissionDenied
        handler(request, queryset)
        return redirect(self._return_to(request))

    def _return_to(self, request):
        fallback = reverse("admin:profiles_profile_changelist")
        referer = request.META.get("HTTP_REFERER", "")
        if not referer:
            return fallback
        ref = urlsplit(referer)
        if ref.netloc == request.get_host() and ref.path == fallback:
            return referer
        return fallback

    @admin.action(permissions=["change"], description="Pause listing")
    def pause_listing(self, request, queryset):
        self._record(
            request,
            self._scoped(queryset).filter(paused=False),
            "paused",
            True,
            "Paused listing",
        )

    @admin.action(permissions=["change"], description="Resume listing")
    def resume_listing(self, request, queryset):
        self._record(
            request,
            self._scoped(queryset).filter(paused=True),
            "paused",
            False,
            "Resumed listing",
        )

    @admin.action(permissions=["change"], description="Suspend listing")
    def suspend_listing(self, request, queryset):
        self._record(
            request,
            self._scoped(queryset).exclude(
                moderation_status=Profile.Moderation.RESTRICTED
            ),
            "moderation_status",
            Profile.Moderation.RESTRICTED,
            "Suspended listing",
        )

    @admin.action(permissions=["change"], description="Return suspended listing to review")
    def return_to_review(self, request, queryset):
        self._record(
            request,
            self._scoped(queryset).filter(
                moderation_status=Profile.Moderation.RESTRICTED
            ),
            "moderation_status",
            Profile.Moderation.PENDING,
            "Returned suspended listing to review",
        )


@admin.register(ContentReport)
class ReportAdmin(ReadOnlyAdmin):
    list_display = ("profile", "reason", "created_at")
    list_filter = ("reason", ("profile", admin.RelatedOnlyFieldListFilter))
    search_fields = ("profile__display_name",)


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
