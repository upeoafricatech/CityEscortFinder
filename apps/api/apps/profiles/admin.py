from datetime import timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit
from uuid import UUID

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.utils import unquote
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import models, transaction
from django.db.models import Prefetch
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.loader import render_to_string
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST, require_safe

from apps.accounts.models import ListingOnboarding
from apps.locations.models import AgencyRosterEntry, MassageAgency
from apps.subscriptions.manual_payment import (
    ManualMembershipPaymentForm,
    manual_membership_rates,
)
from apps.subscriptions.models import (
    MembershipPlan,
    MembershipReceipt,
    OfflinePaymentSubmission,
    Subscription,
)
from apps.subscriptions.terms import continuous_membership_window
from config.owner_sheet import OverviewScope, OwnerSheetAdmin

from .models import (
    ContentReport,
    ContentReportDecision,
    IntroductionTemplate,
    ListingService,
    Profile,
    ProfilePhoto,
    ProfileReview,
    ProfileVideo,
)
from .photos import serve_photo
from .report_review import ReportDecisionForm
from .trash import RETENTION, move_profile_to_trash
from .videos import serve_video


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


ONBOARDING_ORDER = (0, 6, 1, 2, 3, 4, 5)
NEW_ACCOUNT_AGE = timedelta(days=7)
ONBOARDING_LABELS = {
    0: "Listing type",
    6: "Country and WhatsApp",
    1: "Basic information",
    2: "Location",
    3: "About",
    4: "Publication",
    5: "Choose a plan",
}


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


class EscortQueueFilter(admin.SimpleListFilter):
    title = "Queue"
    parameter_name = "queue"

    def lookups(self, request, model_admin):
        return (("edits", "Listing edits"), ("redrafts", "Returned to draft"), ("media", "Media to review"), ("restricted", "Suspended"))

    def queryset(self, request, queryset):
        if self.value() == "redrafts":
            return queryset.filter(moderation_status="draft", listing_edit__status="draft")
        if self.value() == "edits":
            return queryset.filter(moderation_status="approved", listing_edit__status="pending")
        if self.value() == "media":
            return queryset.filter(
                models.Exists(ProfilePhoto.objects.filter(
                    profile_id=models.OuterRef("pk"), status=ProfileVideo.Status.PENDING,
                ))
                | models.Exists(ProfileVideo.objects.filter(
                    profile_id=models.OuterRef("pk"), status=ProfileVideo.Status.PENDING,
                ))
            )
        if self.value() == "restricted":
            return queryset.filter(moderation_status=Profile.Moderation.RESTRICTED)
        return queryset


class EscortMembershipFilter(admin.SimpleListFilter):
    title = "Membership"
    parameter_name = "tier"
    field_path = "membership"

    def lookups(self, request, model_admin):
        return (("regular", "Regular"), ("vip", "VIP"), ("vvip", "VVIP"), ("agency", "Agency Diamond"))

    def queryset(self, request, queryset):
        if self.value() == "agency":
            return queryset.filter(
                models.Q(agency_name__isnull=False)
                | models.Q(display_membership_audience=MembershipPlan.Audience.ORGANISATION)
            )
        if self.value() in {"regular", "vip", "vvip"}:
            return queryset.filter(
                display_membership_audience=MembershipPlan.Audience.INDIVIDUAL,
                display_membership_tier="" if self.value() == "regular" else self.value(),
            )
        return queryset


class EscortPublicationFilter(admin.SimpleListFilter):
    title = "Publication"
    parameter_name = "publication"
    field_path = "publication_status"

    def lookups(self, request, model_admin):
        return (("live", "Live"), ("photo", "Awaiting photo review"), ("private", "Private or unpublished"))

    def queryset(self, request, queryset):
        if self.value() == "live":
            return queryset.filter(publicly_live=True)
        if self.value() == "photo":
            return queryset.filter(
                publicly_live=False, paused=False, moderation_status=Profile.Moderation.APPROVED,
                main_photo_status=ProfileVideo.Status.PENDING,
            )
        if self.value() == "private":
            return queryset.filter(publicly_live=False)
        return queryset


class EscortAgeFilter(admin.SimpleListFilter):
    title = "Declared age"
    parameter_name = "age_band"
    field_path = "declared_age"
    bands = {"18-24": (18, 24), "25-34": (25, 34), "35-44": (35, 44), "45+": (45, 120)}

    def lookups(self, request, model_admin):
        return (*((band, band.replace("-", "–")) for band in self.bands), ("unknown", "Not provided"))

    def queryset(self, request, queryset):
        if self.value() == "unknown":
            return queryset.filter(declared_age__isnull=True)
        if self.value() in self.bands:
            return queryset.filter(declared_age__range=self.bands[self.value()])
        return queryset


@admin.register(Profile)
class ProfileAdmin(ReadOnlyAdmin):
    change_form_template = "admin/directory_form.html"
    fieldsets = (
        ("Verification", {"fields": ("verified_birth_date", "age_verified_at", "identity_verified_at",
                                     "publication_consent", "moderation_status", "paused")}),
        ("Listing details", {"fields": ("owner", "display_name", "contact_phone", "city", "area",
                                       "additional_cities", "nearby_areas")}),
        ("Public profile", {"fields": ("introduction", "introduction_template", "availability",
                                      "services", "meeting_preferences", "languages", "interests")}),
        ("Personal details", {"fields": ("declared_age", "show_age", "gender", "orientation", "ethnicity",
                                        "nationality", "body_type", "bust_size", "share_appearance",
                                        "share_demographics")}),
    )
    def get_actions(self, request):
        actions = super().get_actions(request)
        if settings.PRODUCTION:
            for name in ("record_adult_age", "record_identity"):
                actions.pop(name, None)
        return actions

    actions = (
        "record_adult_age",
        "record_identity",
        "approve_review",
        "reject_review",
        "pause_listing",
        "resume_listing",
        "suspend_listing",
        "reactivate_listing",
        "return_to_review",
    )
    list_per_page = 100
    ordering = ("-owner__date_joined", "-pk")
    list_display_links = None
    list_display = (
        "profile_name",
        "membership",
        "listing_location",
        "listing_area",
        "gender",
        "declared_age",
        "moderation_status",
        "publication_status",
        "reports",
        "account_activity",
        "row_actions",
    )
    change_list_template = "admin/sheet_change_list.html"
    search_fields = ("display_name", "owner__email", "city__name")
    list_filter = (
        EscortQueueFilter,
        OverviewScope,
        EscortMembershipFilter,
        EscortPublicationFilter,
        EscortAgeFilter,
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
        "nationality",
        "body_type",
        "bust_size",
        "share_appearance",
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

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(
            request, {"title": "Escorts", **(extra_context or {})}
        )
        if isinstance(response, TemplateResponse) and "cl" in response.context_data:
            changelist = response.context_data["cl"]
            queue = next(item for item in changelist.filter_specs if isinstance(item, EscortQueueFilter))
            response.context_data["escort_queues"] = [
                {**choice, "display": "All escorts" if index == 0 else choice["display"]}
                for index, choice in enumerate(queue.choices(changelist))
            ]
        return response

    @admin.display(description="Location", ordering="city__name", empty_value="—")
    def listing_location(self, obj):
        if obj.city_id:
            return format_html('{}<small>{}</small>', obj.city.name, obj.city.region.country.name)

    @admin.display(description="Neighbourhood", ordering="area__name", empty_value="—")
    def listing_area(self, obj):
        if obj.area_id:
            return obj.area.name

    def get_queryset(self, request):
        now = timezone.now()
        active = Subscription.objects.filter(
            plan__audience=MembershipPlan.Audience.INDIVIDUAL,
            owner_id=models.OuterRef("owner_id"),
            country_id=models.OuterRef("city__region__country_id"),
            status=Subscription.Status.ACTIVE,
            starts_at__lte=now,
            ends_at__gt=now,
        ).order_by("-ends_at")
        roster = AgencyRosterEntry.objects.filter(
            profile_id=models.OuterRef("pk"), status=AgencyRosterEntry.Status.ACTIVE,
        )
        selected_plan = "owner__listingonboarding__rate__plan"
        recorded_till = MembershipReceipt.objects.filter(
            subscription__owner_id=models.OuterRef("owner_id"),
            reference=models.OuterRef("reference"),
        )
        pending_till = OfflinePaymentSubmission.objects.filter(rate__isnull=False, rejected_at__isnull=True).exclude(
            models.Exists(recorded_till)
        ).select_related("rate__country", "rate__plan")
        return (
            super()
            .get_queryset(request)
            .available()
            .select_related(
                "city__region__country",
                "area",
                "owner",
                "owner__listingonboarding__country",
                "owner__listingonboarding__rate__plan",
                "owner__listingonboarding__agency_city",
                "owner__listingonboarding__agency_area",
            )
            .prefetch_related(
                Prefetch("owner__offlinepaymentsubmission_set", queryset=pending_till, to_attr="pending_till_submissions"),
                Prefetch("photos", queryset=ProfilePhoto.objects.defer("data")),
                Prefetch("videos", queryset=ProfileVideo.objects.defer("data")),
                Prefetch(
                    "city__region__country__membershiprate_set",
                    queryset=manual_membership_rates(),
                    to_attr="manual_rates",
                ),
                "services",
                "nearby_areas",
                "additional_cities",
            )
            .with_main_photo_review()
            .annotate(
                publication_ready=models.Exists(
                    Profile.objects.ready_for_publication(allow_inactive=True).filter(
                        pk=models.OuterRef("pk")
                    )
                ),
                publicly_live=models.Exists(Profile.objects.published(at=now, include_samples=True).filter(pk=models.OuterRef("pk"))),
                membership_audience=models.Subquery(
                    active.values("plan__audience")[:1]
                ),
                membership_name=models.Subquery(active.values("plan__name")[:1]),
                membership_slug=models.Subquery(active.values("plan__slug")[:1]),
                membership_tier=models.Subquery(active.values("plan__directory_tier")[:1]),
                membership_term=models.Subquery(
                    active.values("receipt__term_days")[:1]
                ),
                membership_starts=models.Subquery(active.values("starts_at")[:1]),
                membership_ends=models.Subquery(active.values("ends_at")[:1]),
                agency_name=models.Subquery(roster.values("agency__name")[:1]),
                report_count=models.Count("contentreport", distinct=True),
                impersonation_count=models.Count(
                    "contentreport",
                    filter=models.Q(
                        contentreport__reason=ContentReport.Reason.IMPERSONATION
                    ),
                    distinct=True,
                ),
            )
            .annotate(
                display_membership_audience=models.Case(
                    models.When(membership_ends__isnull=False, then="membership_audience"),
                    default=f"{selected_plan}__audience",
                ),
                effective_plan_tier=models.Case(
                    models.When(membership_ends__isnull=False, then="membership_tier"),
                    default=f"{selected_plan}__directory_tier",
                ),
                effective_plan_slug=models.Case(
                    models.When(membership_ends__isnull=False, then="membership_slug"),
                    default=f"{selected_plan}__slug",
                ),
            )
            .annotate(
                display_membership_tier=models.Case(
                    models.When(
                        effective_plan_tier="",
                        effective_plan_slug__in=MembershipPlan.DirectoryTier.values,
                        then="effective_plan_slug",
                    ),
                    default="effective_plan_tier",
                    output_field=models.CharField(),
                ),
            )
        )

    def get_urls(self):
        return [
            path("trash/", self.admin_site.admin_view(require_safe(self.trash)), name="profile-trash"),
            path("<uuid:pk>/sample-edit/", self.admin_site.admin_view(require_POST(self.sample_edit)), name="profile-sample-edit"),
            path("trash/<str:kind>/<uuid:pk>/restore/", self.admin_site.admin_view(require_POST(self.restore_trash)), name="profile-trash-restore"),
            path(
                "publication-status/",
                self.admin_site.admin_view(require_safe(self.publication_status_data)),
                name="profile-publication-status",
            ),
            path(
                "<uuid:pk>/manage-panel/",
                self.admin_site.admin_view(require_safe(self.manage_panel)),
                name="profile-manage-panel",
            ),
            path(
                "<uuid:pk>/hold/<str:decision>/",
                self.admin_site.admin_view(require_POST(self.hold)),
                name="profile-hold",
            ),
            path(
                "<uuid:pk>/review-edit/",
                self.admin_site.admin_view(require_POST(self.review_edit)),
                name="profile-review-edit",
            ),
            *super().get_urls(),
        ]

    @transaction.atomic
    def sample_edit(self, request, pk):
        from .models import local_cards_enabled
        from .views import DraftSerializer, stage_approved_edit

        if not local_cards_enabled() or not self.has_change_permission(request):
            raise PermissionDenied
        profile = get_object_or_404(
            Profile.objects.available().select_for_update(), pk=pk, local_sample__isnull=False,
            moderation_status=Profile.Moderation.APPROVED,
        )
        if (profile.listing_edit or {}).get("status") == "pending":
            return JsonResponse({"detail": "Review the existing edit first."}, status=409)
        data = DraftSerializer(profile, data={"display_name": request.POST.get("sample_name")}, partial=True)
        if not data.is_valid() or not data.validated_data.get("display_name"):
            return JsonResponse(data.errors or {"detail": "Enter a name."}, status=400)
        stage_approved_edit(profile, data, {})
        self.log_change(request, profile, "Simulated local profile edit")
        return redirect("admin:profiles_profile_change", pk)

    @transaction.atomic
    def review_edit(self, request, pk):
        from config.staff_access import console_role

        from .views import DraftSerializer
        if console_role(request.user) != "moderator" and not self.has_change_permission(request):
            raise PermissionDenied
        profile = get_object_or_404(
            Profile.objects.available().select_for_update(), pk=pk, moderation_status=Profile.Moderation.APPROVED,
        )
        edit = profile.listing_edit or {}
        decision = request.POST.get("edit_decision")
        if edit.get("status") != "pending" or decision not in ("approve", "reject") or (
            request.POST.get("edit_version") != edit["version"]
        ):
            return JsonResponse({"detail": "The edit changed. Reload before reviewing."}, status=409)
        if decision == "approve":
            data = DraftSerializer(profile, data=edit["changes"], partial=True)
            if not data.is_valid():
                return JsonResponse(data.errors, status=400)
            if not data.validated_data.get("city", profile.city) or not data.validated_data.get(
                "display_name", profile.display_name
            ):
                return JsonResponse({"detail": "A name and city are required."}, status=400)
            template = profile.introduction_template
            if "introduction" in data.validated_data:
                template = "" if data.validated_data["introduction"] else template or IntroductionTemplate.current_text()
            data.save(listing_edit=None, introduction_template=template)
        else:
            profile.listing_edit = {"status": "rejected"}
            profile.save(update_fields=["listing_edit", "updated_at"])
        self.log_change(request, profile, "Listing edits approved" if decision == "approve" else "Listing edits rejected")
        self.message_user(request, "Listing edits approved." if decision == "approve" else "Listing edits declined.")
        if not request.user.is_superuser:
            return redirect("admin:review-desk")
        return redirect("admin:profiles_profile_change", pk)

    def trash(self, request):
        if not self.has_change_permission(request):
            raise PermissionDenied
        profiles = Profile.objects.filter(
            trashed_at__isnull=False, owner__trashed_at__isnull=True,
        ).select_related("owner").annotate(purge_at=models.F("trashed_at") + RETENTION).order_by("-trashed_at", "pk")
        accounts = get_user_model().objects.filter(trashed_at__isnull=False).annotate(
            purge_at=models.F("trashed_at") + RETENTION,
        ).order_by("-trashed_at", "pk")
        query = request.GET.get("q", "").strip()
        if query:
            profiles = profiles.filter(models.Q(display_name__icontains=query) | models.Q(owner__email__icontains=query))
            accounts = accounts.filter(email__icontains=query)
        if request.GET.get("expiry") == "soon":
            profiles = profiles.order_by("trashed_at", "pk")
            accounts = accounts.order_by("trashed_at", "pk")
        return TemplateResponse(request, "admin/escort_trash.html", {
            **self.admin_site.each_context(request),
            "title": "Escort Trash",
            "profiles": Paginator(profiles, 25).get_page(request.GET.get("profiles")),
            "accounts": Paginator(accounts, 25).get_page(request.GET.get("accounts")),
            "cutoff": timezone.now() - RETENTION,
        })

    @transaction.atomic
    def restore_trash(self, request, kind, pk):
        if not self.has_change_permission(request):
            raise PermissionDenied
        users = get_user_model().objects.select_for_update()
        cutoff = timezone.now() - RETENTION
        if kind == "profile":
            owner_id = get_object_or_404(Profile.objects.only("owner_id"), pk=pk).owner_id
            owner = get_object_or_404(users, pk=owner_id, trashed_at__isnull=True)
            record = get_object_or_404(Profile.objects.select_for_update(), pk=pk, owner=owner, trashed_at__gt=cutoff)
            record.trashed_at = None
            record.save(update_fields=["trashed_at", "updated_at"])
        elif kind == "account":
            record = get_object_or_404(
                users, pk=pk, trashed_at__gt=cutoff, is_staff=False, is_superuser=False, console_access_granted=False,
            )
            Profile.objects.filter(owner=record).update(paused=True)
            MassageAgency.objects.filter(owner=record).update(approved=False)
            record.trashed_at = None
            record.is_active = True
            record.save(update_fields=["trashed_at", "is_active"])
        else:
            raise Http404
        self.log_change(request, record, "Restored from Trash")
        self.message_user(request, "Restored from Trash.")
        return redirect("admin:profile-trash")

    @staticmethod
    def _visibility_label(profile):
        if profile.publicly_live:
            return "Live"
        if profile.moderation_status == Profile.Moderation.RESTRICTED:
            return "Suspended"
        if profile.paused and profile.moderation_status == Profile.Moderation.APPROVED:
            return "Unpublished"
        if profile.moderation_status == Profile.Moderation.APPROVED:
            if profile.main_photo_status == ProfileVideo.Status.PENDING:
                return "Awaiting photo review"
            if profile.main_photo_status == ProfileVideo.Status.REJECTED:
                return "Main photo rejected"
        return "Private"

    @admin.display(description="Publication", ordering="paused")
    def publication_status(self, obj):
        return format_html(
            '<div class="profile-publication" data-publication-id="{}" data-status-url="{}" '
            'data-manage-url="{}" data-live="{}" data-paused="{}"><strong data-publication-label>{}</strong>'
            '<time data-publication-countdown role="timer" aria-label="Listing time remaining" hidden></time></div>',
            obj.pk, reverse("admin:profile-publication-status"),
            reverse("admin:profile-manage-panel", args=[obj.pk]),
            "true" if obj.publicly_live else "false", str(obj.paused).lower(), self._visibility_label(obj),
        )

    def publication_status_data(self, request):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        ids = request.GET.getlist("id")
        if not ids or len(ids) > self.list_max_show_all:
            return JsonResponse({"profiles": {}})
        try:
            ids = [UUID(value) for value in ids]
        except ValueError:
            return JsonResponse({"error": "Invalid profile selection."}, status=400)

        at = timezone.now()
        profiles = list(
            Profile.objects.available().filter(pk__in=ids)
            .select_related("city__region")
            .with_active_membership(at)
            .with_main_photo_review()
            .annotate(publicly_live=models.Exists(Profile.objects.published(at=at, include_samples=True).filter(pk=models.OuterRef("pk"))))
        )
        paid_profiles = [profile for profile in profiles if profile.publicly_live and profile.active_membership]
        terms_by_market = {}
        if paid_profiles:
            terms = Subscription.objects.filter(
                plan__audience=MembershipPlan.Audience.INDIVIDUAL,
                owner_id__in=[profile.owner_id for profile in paid_profiles],
                status=Subscription.Status.ACTIVE,
                ends_at__gt=at,
            ).order_by("starts_at", "pk")
            for term in terms:
                terms_by_market.setdefault((term.owner_id, term.country_id), []).append(term)

        states = {}
        for profile in profiles:
            end = None
            if profile.publicly_live:
                if profile.active_membership:
                    terms = terms_by_market.get((profile.owner_id, profile.city.region.country_id), [])
                    current, paid_end, _ = continuous_membership_window(terms, at)
                    end = paid_end if current else None
                else:
                    end = profile.publication_override_ends_at
            states[str(profile.pk)] = {
                "label": self._visibility_label(profile),
                "live": profile.publicly_live,
                "ends_at": end.isoformat() if end else None,
                "paused": profile.paused,
                "membership": profile.active_membership,
            }
        return JsonResponse({"profiles": states})

    def manage_panel(self, request, pk):
        profile = get_object_or_404(self.get_queryset(request), pk=pk)
        if not self.has_change_permission(request, profile):
            raise PermissionDenied
        return TemplateResponse(request, "admin/profile_actions.html", {
            "profile": profile, "actions": self._menu_actions(profile),
        })

    def has_change_permission(self, request, obj=None):
        user = request.user
        return user.is_active and user.is_staff and user.is_superuser

    def save_model(self, request, obj, form, change):
        obj.save(update_fields=["verified_birth_date", "updated_at"])

    @admin.action(permissions=["change"], description="Record confirmed adult age")
    def record_adult_age(self, request, queryset):
        if settings.PRODUCTION:
            raise PermissionDenied("Use the review desk with a case reference.")
        self._record(
            request,
            queryset.filter(age_verified_at__isnull=True),
            "age_verified_at",
            timezone.now(),
            "Recorded confirmed adult age",
        )

    @admin.action(permissions=["change"], description="Record confirmed identity")
    def record_identity(self, request, queryset):
        if settings.PRODUCTION:
            raise PermissionDenied("Use the review desk with a case reference.")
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

    def _review(self, request, queryset, decision, *, pending_only=True):
        if pending_only:
            queryset = queryset.filter(moderation_status=Profile.Moderation.PENDING)
        else:
            queryset = queryset.exclude(
                moderation_status__in=[Profile.Moderation.RESTRICTED, decision]
            )
        self._record(
            request,
            queryset,
            "moderation_status",
            decision,
            f"Profile content review: {decision.label}",
        )

    @transaction.atomic
    def _record(self, request, queryset, field, value, message):
        self._apply(request, queryset, {field: value}, message)

    @transaction.atomic
    def _apply(self, request, queryset, changes, message):
        if not self.has_change_permission(request):
            raise PermissionDenied
        count = 0
        for profile in queryset.select_related(None).select_for_update().order_by("pk"):
            fields = changes(profile) if callable(changes) else changes
            for field, value in fields.items():
                setattr(profile, field, value)
            profile.save(update_fields=[*fields, "updated_at"])
            self.log_change(request, profile, message)
            count += 1
        self.message_user(request, f"{message}. Updated {count} profile(s).")

    def _scoped(self, queryset):
        return Profile.objects.filter(pk__in=queryset.values("pk"))

    @admin.display(description="Membership", ordering="membership_ends")
    def membership(self, obj):
        name = obj.membership_name
        tier = obj.display_membership_tier
        if not obj.membership_ends:
            setup = getattr(obj.owner, "listingonboarding", None)
            rate = setup.rate if setup else None
            name = rate.plan.name if rate else ""
            qualifier = "Owner authorized" if obj.has_publication_override() else "Selected" if rate else ""
            term = f"{rate.duration_days} days" if rate else ""
        else:
            days = obj.membership_term
            if not days and obj.membership_starts:
                days = max(1, round((obj.membership_ends - obj.membership_starts).total_seconds() / 86400))
            term = membership_kind(obj.membership_audience, days)
            qualifier = ""
        if obj.display_membership_audience == MembershipPlan.Audience.ORGANISATION:
            tier = "agency"
        elif name and not tier:
            tier = "regular"
        return mark_safe(render_to_string("admin/escort_membership.html", {
            "tier": tier, "name": name, "term": term, "qualifier": qualifier,
            "agency_name": obj.agency_name,
        }))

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

    @admin.display(description="Display name", ordering="display_name")
    def profile_name(self, obj):
        name = obj.display_name or "Unnamed profile"
        new_account = obj.owner.date_joined >= timezone.now() - NEW_ACCOUNT_AGE
        pending_media = any(
            item.status == ProfileVideo.Status.PENDING
            for media in (obj.photos.all(), obj.videos.all())
            for item in media
        )
        return mark_safe(
            render_to_string(
                "admin/profile_row.html",
                {
                    "name": name,
                    "profile_id": obj.pk,
                    "new_account": new_account,
                    "pending_media": pending_media,
                    "change_url": reverse(
                        "admin:profiles_profile_change", args=[obj.pk]
                    ),
                    "summary": self.profile_summary(obj),
                },
            )
        )

    @admin.display(description="Actions")
    def row_actions(self, obj):
        return format_html(
            '<button type="button" class="profile-manage-toggle" aria-expanded="false" '
            'aria-controls="manage-{}">Manage</button>',
            obj.pk,
        )

    def profile_summary(self, obj):
        return mark_safe(
            render_to_string(
                "admin/profile_summary.html",
                {
                    "profile": obj,
                    "onboarding": self._onboarding(obj),
                    "actions": self._menu_actions(obj),
                },
            )
        )

    def _onboarding(self, obj):
        try:
            setup = obj.owner.listingonboarding
        except ListingOnboarding.DoesNotExist:
            return None
        label = ONBOARDING_LABELS.get(setup.step, "Unknown step")
        position = (
            ONBOARDING_ORDER.index(setup.step) + 1
            if setup.step in ONBOARDING_ORDER
            else None
        )
        plan = "Not chosen"
        if setup.rate_id and setup.rate.plan_id:
            plan = (
                f"{setup.rate.plan.name} · "
                f"{membership_kind(setup.rate.plan.audience, setup.rate.duration_days)}"
            )
        return {
            "kind": setup.get_kind_display(),
            "step": f"Step {position} of 7 · {label}" if position else label,
            "country": setup.country.name if setup.country_id else "Not chosen",
            "plan": plan,
            "agency": setup.kind == ListingOnboarding.Kind.ORGANISATION,
            "agency_name": setup.agency_name,
            "agency_phone": setup.agency_contact_phone,
            "agency_website": setup.agency_website,
            "agency_city": setup.agency_city.name if setup.agency_city_id else "",
            "agency_area": setup.agency_area.name if setup.agency_area_id else "",
            "agency_consent": setup.agency_consent,
            "agency_description": setup.agency_description,
        }

    def _menu_actions(self, obj):
        def action(decision, label, tone, confirm, **options):
            return {
                "decision": decision,
                "label": label,
                "tone": tone,
                "confirm": confirm,
                **options,
            }

        status = obj.moderation_status
        if status == Profile.Moderation.RESTRICTED:
            actions = [
                action(
                    "reactivate",
                    "Unsuspend profile",
                    "reactivate",
                    "Restore the review and pause status from before suspension?",
                ),
                action(
                    "review",
                    "Return to review",
                    "resume",
                    "Lift the suspension and send the listing back for review?",
                ),
            ]
        else:
            actions = [
                action(
                    "unpublish",
                    "Unpublish profile",
                    "pause",
                    "Hide the profile and remove any payment override? Confirmed payments stay on record.",
                )
                if not obj.paused
                and obj.publication_ready
                and (obj.membership_ends or obj.has_publication_override())
                else self._publish_action(obj),
                action(
                    "suspend",
                    "Suspend profile",
                    "suspend",
                    "Hide the profile and block media uploads and review submissions? The member keeps access to billing and settings. Unsuspending restores the previous listing status.",
                ),
            ]
            if obj.city_id:
                rates = {rate.pk: rate for rate in obj.city.region.country.manual_rates}
                for submission in obj.owner.pending_till_submissions:
                    if submission.rate.country_id == obj.city.region.country_id:
                        rates.setdefault(submission.rate_id, submission.rate)
                if rates:
                    actions.append(action(
                        "record-payment",
                        "Record renewal" if obj.membership_ends or obj.publication_override_ends_at else "Record payment",
                        "approve",
                        "Record a payment already received. This issues a receipt and adds the chosen term to any time remaining. A paused listing stays paused.",
                        manual_rates=rates.values(),
                        payment_timezone=timezone.get_current_timezone_name(),
                        payment_only=True,
                        payment_time=timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
                    ))
            if status != Profile.Moderation.APPROVED:
                actions.append(
                    action(
                        "approve",
                        "Approve listing",
                        "approve",
                        "Approve the listing content for publication?",
                    )
                )
            if status != Profile.Moderation.REJECTED:
                actions.append(
                    action(
                        "reject",
                        "Reject listing",
                        "reject",
                        "Mark the listing as needing changes and hide it from the directory?",
                    )
                )

        actions.append(
            action(
                "trash", "Delete profile", "delete",
                "Move this profile to Trash? The listing and its media will be hidden immediately. You can restore it within 30 days. After that, the profile and its data are permanently removed.",
                confirm_label="Move to Trash",
            )
        )
        actions.append(
            action(
                "clear-age",
                "Revoke age verification",
                "verify",
                "Remove the recorded age verification and verified birth date?",
            )
            if obj.age_verified_at
            else action(
                "record-age",
                "Record adult age",
                "verify",
                "Have you checked the member’s proof of age?",
            )
        )
        actions.append(
            action(
                "clear-identity",
                "Revoke identity verification",
                "verify",
                "Remove the recorded identity verification?",
            )
            if obj.identity_verified_at
            else action(
                "record-identity",
                "Record identity",
                "verify",
                "Have you checked the member’s proof of identity?",
            )
        )
        if settings.PRODUCTION:
            actions = [item for item in actions if item["decision"] not in {"record-age", "record-identity"}]
        groups = {
            "Publication": {"publish", "unpublish", "approve", "reject"},
            "Membership": {"record-payment"},
            "Restrictions": {"suspend", "reactivate", "review", "trash"},
        }
        for item in actions:
            item["group"] = next(
                (group for group, decisions in groups.items() if item["decision"] in decisions),
                "Verification",
            )
        order = (*groups, "Verification")
        return sorted(actions, key=lambda item: order.index(item["group"]))

    @staticmethod
    def _override_rate(profile):
        setup = getattr(profile.owner, "listingonboarding", None)
        rate = setup.rate if setup and setup.kind == ListingOnboarding.Kind.INDIVIDUAL else None
        if (
            rate
            and profile.city_id
            and rate.country_id == profile.city.region.country_id
            and rate.plan.audience == MembershipPlan.Audience.INDIVIDUAL
            and not rate.plan.archived
            and rate.duration_days > 0
        ):
            return rate
        return None

    def _publish_action(self, obj):
        action = {"decision": "publish", "label": "Publish profile", "tone": "approve"}
        if not obj.publication_ready:
            return {
                **action,
                "confirm": "Resolve these issues before publishing.",
                "blockers": list(obj.publication_blockers().values()),
                "can_confirm": False,
            }
        has_access = bool(obj.membership_ends or obj.has_publication_override())
        override_rate = self._override_rate(obj) if not has_access else None
        photo_wait = obj.main_photo_status in {
            ProfileVideo.Status.PENDING,
            ProfileVideo.Status.REJECTED,
        }
        notes = []
        if not obj.owner.is_active:
            notes.append("Publishing will reactivate the member’s account.")
        if obj.main_photo_status == ProfileVideo.Status.PENDING:
            notes.append(
                "The main photo is pending review. The listing will go live when that photo is approved."
            )
        elif obj.main_photo_status == ProfileVideo.Status.REJECTED:
            notes.append(
                "The main photo was rejected. The listing will stay private until a main photo is approved."
            )
        if not has_access:
            notes.append("There is no active membership for this market.")
            if override_rate:
                notes.append(
                    f"Publishing without payment confirmation authorizes {override_rate.duration_days} days and creates no receipt."
                )
            else:
                notes.append("The member needs to select a plan for this market before you can override payment confirmation. You can also record a payment already received.")
        return {
            **action,
            "confirm": "Make this listing public?"
            if has_access and not photo_wait
            else "Review the publication conditions below.",
            "blockers": notes,
            "can_confirm": has_access or override_rate is not None,
            "confirm_label": "Publish after photo approval"
            if photo_wait
            else "Publish profile",
            "allow_override": override_rate is not None,
            "manual_rates": obj.city.region.country.manual_rates
            if not has_access
            else [],
            "payment_timezone": timezone.get_current_timezone_name(),
            "payment_time": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
        }

    def hold(self, request, pk, decision):
        if not self.has_change_permission(request):
            raise PermissionDenied
        queryset = Profile.objects.available().filter(pk=pk)
        if not queryset.exists():
            raise PermissionDenied
        handler = {
            "pause": self.pause_listing,
            "resume": self.resume_listing,
            "suspend": self.suspend_listing,
            "reactivate": self.reactivate_listing,
            "review": self.return_to_review,
            "approve": lambda req, qs: self._review(
                req, qs, Profile.Moderation.APPROVED, pending_only=False
            ),
            "reject": lambda req, qs: self._review(
                req, qs, Profile.Moderation.REJECTED, pending_only=False
            ),
            "record-age": self.record_adult_age,
            "record-identity": self.record_identity,
            "publish": self.publish_profile,
            "record-payment": self.record_profile_payment,
            "unpublish": self.unpublish_profile,
            "clear-age": self.clear_age_verification,
            "clear-identity": self.clear_identity_verification,
            "trash": self.trash_profile,
        }.get(decision)
        if handler is None:
            raise PermissionDenied
        response = handler(request, queryset)
        prefix = (
            "quick-manage" if request.POST.get("_manage_mode") == "quick" else "manage"
        )
        return (
            response
            if response is not None
            else redirect(f"{self._return_to(request)}#{prefix}-{pk}")
        )

    @transaction.atomic
    def trash_profile(self, request, queryset):
        owner_id = get_object_or_404(queryset.only("owner_id")).owner_id
        get_object_or_404(get_user_model().objects.select_for_update(), pk=owner_id, trashed_at__isnull=True)
        profile = get_object_or_404(queryset.select_for_update(of=("self",)))
        move_profile_to_trash(profile)
        self.log_change(request, profile, "Moved profile to Trash")
        self.message_user(request, "Profile moved to Trash.")
        return redirect(self._return_to(request))

    def publish_profile(self, request, queryset):
        try:
            with transaction.atomic():
                owner_id = get_object_or_404(queryset.only("owner_id")).owner_id
                owner = get_object_or_404(
                    get_user_model().objects.select_for_update(), pk=owner_id
                )
                profile = get_object_or_404(queryset.select_for_update())
                eligible = Profile.objects.filter(pk=profile.pk)
                if not eligible.ready_for_publication(allow_inactive=True).exists():
                    raise ValidationError(list(profile.publication_blockers().values()))

                now = timezone.now()
                active = (
                    eligible.with_active_membership(at=now)
                    .filter(active_membership=True)
                    .exists()
                )
                receipt = None
                mode = request.POST.get("publication_mode")
                override = profile.has_publication_override(now) and not active
                override_end = profile.publication_override_ends_at if override else None
                if not active and mode == "override":
                    rate = self._override_rate(profile)
                    if not rate:
                        raise ValidationError(
                            "The member needs to select a plan for this market before you can override payment confirmation."
                        )
                    override = True
                    if not override_end:
                        override_end = now + timedelta(days=rate.duration_days)
                elif not active and (mode == "manual" or "manual-rate" in request.POST):
                    receipt = self._record_membership_payment(request, profile, now)
                    override = False
                    override_end = None
                elif not active and not override:
                    raise ValidationError(
                        "There is no active membership. Record a verified payment or choose the payment override."
                    )

                activated = not owner.is_active
                if activated:
                    owner.is_active = True
                    owner.save(update_fields=["is_active"])
                profile.paused = False
                profile.publication_payment_override = override
                profile.publication_override_ends_at = override_end
                profile.save(
                    update_fields=[
                        "paused",
                        "publication_payment_override",
                        "publication_override_ends_at",
                        "updated_at",
                    ]
                )
                photo_pending = (
                    eligible.with_main_photo_review()
                    .filter(
                        main_photo_status__in=[
                            ProfileVideo.Status.PENDING,
                            ProfileVideo.Status.REJECTED,
                        ]
                    )
                    .exists()
                )
                if not photo_pending and not eligible.published(at=now).exists():
                    raise ValidationError(
                        "The profile does not currently meet the publication requirements."
                    )
                message = (
                    "Publication approved. The profile will go live after its main photo is approved."
                    if photo_pending
                    else "Profile published."
                )
                if receipt:
                    message = f"Manual membership payment recorded. {message}"
                elif override:
                    message = f"Publication without payment confirmation authorized. {message}"
                audit = message
                if receipt:
                    audit = f"{audit} Receipt #{receipt.pk}."
                if activated:
                    audit = f"{audit} Member account activated."
                self.log_change(
                    request,
                    profile,
                    audit,
                )
        except ValidationError as error:
            message = " ".join(error.messages)
            if request.headers.get("Accept") == "application/json":
                return JsonResponse({"error": message}, status=400)
            self.message_user(request, message, messages.ERROR)
        else:
            self.message_user(request, message)
            if request.headers.get("Accept") == "application/json":
                return JsonResponse({"profile_id": str(profile.pk)})

    def _record_membership_payment(self, request, profile, now):
        form = ManualMembershipPaymentForm(
            profile.city.region.country_id, now, request.POST, prefix="manual", owner_id=profile.owner_id,
        )
        if not form.is_valid():
            errors = (
                f"{form.fields[field].label}: {error}" if field in form.fields else str(error)
                for field, field_errors in form.errors.items()
                for error in field_errors
            )
            raise ValidationError(" ".join(errors))
        return form.record(
            profile.owner_id,
            credit_until=profile.publication_override_ends_at if profile.has_publication_override(now) else None,
        )

    def record_profile_payment(self, request, queryset):
        try:
            with transaction.atomic():
                owner_id = get_object_or_404(queryset.only("owner_id")).owner_id
                get_object_or_404(get_user_model().objects.select_for_update(), pk=owner_id)
                profile = get_object_or_404(queryset.select_for_update())
                if not profile.city_id or profile.moderation_status == Profile.Moderation.RESTRICTED:
                    raise ValidationError("This listing cannot receive a membership payment.")
                receipt = self._record_membership_payment(request, profile, timezone.now())
                if profile.publication_payment_override:
                    profile.publication_payment_override = False
                    profile.publication_override_ends_at = None
                    profile.save(update_fields=["publication_payment_override", "publication_override_ends_at", "updated_at"])
                self.log_change(request, profile, f"Manual membership payment recorded. Receipt #{receipt.pk}.")
        except ValidationError as error:
            message = " ".join(error.messages)
            if request.headers.get("Accept") == "application/json":
                return JsonResponse({"error": message}, status=400)
            self.message_user(request, message, messages.ERROR)
        else:
            self.message_user(request, "Manual membership payment recorded.", messages.SUCCESS)
            if request.headers.get("Accept") == "application/json":
                return JsonResponse({"profile_id": str(profile.pk)})

    @admin.display(description="Account activity", ordering="owner__date_joined")
    def account_activity(self, obj):
        owner = obj.owner
        last_seen = max(
            filter(None, (owner.last_activity_at, owner.last_login)), default=None
        )
        return format_html(
            '<span>Joined {}</span><small>{}</small>',
            timezone.localtime(owner.date_joined).strftime("%d %b %Y"),
            f"Last active {timezone.localtime(last_seen):%d %b %Y, %H:%M}" if last_seen else "No activity recorded",
        )

    def _return_to(self, request):
        fallback = reverse("admin:profiles_profile_changelist")
        referer = request.META.get("HTTP_REFERER", "")
        if not referer:
            return fallback
        ref = urlsplit(referer)
        if ref.netloc == request.get_host() and ref.path == fallback:
            return ref._replace(scheme="", netloc="", fragment="").geturl()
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
            self._scoped(queryset)
            .filter(paused=True)
            .exclude(moderation_status=Profile.Moderation.RESTRICTED),
            "paused",
            False,
            "Resumed listing",
        )

    @admin.action(permissions=["change"], description="Suspend listing")
    def suspend_listing(self, request, queryset):
        self._apply(
            request,
            self._scoped(queryset).exclude(
                moderation_status=Profile.Moderation.RESTRICTED
            ),
            lambda profile: {
                "suspended_from_status": profile.moderation_status,
                "suspended_from_paused": profile.paused,
                "moderation_status": Profile.Moderation.RESTRICTED,
                "paused": True,
            },
            "Suspended listing",
        )

    @admin.action(permissions=["change"], description="Reactivate suspended listing")
    def reactivate_listing(self, request, queryset):
        self._apply(
            request,
            self._scoped(queryset).filter(
                moderation_status=Profile.Moderation.RESTRICTED
            ),
            lambda profile: {
                "moderation_status": profile.suspended_from_status
                or Profile.Moderation.PENDING,
                "paused": profile.suspended_from_paused,
                "suspended_from_status": "",
                "suspended_from_paused": True,
            },
            "Unsuspended listing",
        )

    @admin.action(permissions=["change"], description="Return listing to review")
    def return_to_review(self, request, queryset):
        self._apply(
            request,
            self._scoped(queryset).exclude(
                moderation_status=Profile.Moderation.PENDING
            ),
            {
                "moderation_status": Profile.Moderation.PENDING,
                "suspended_from_status": "",
                "suspended_from_paused": True,
            },
            "Returned listing to review",
        )

    def unpublish_profile(self, request, queryset):
        self._apply(
            request,
            queryset,
            {"paused": True, "publication_payment_override": False, "publication_override_ends_at": None},
            "Unpublished listing and removed payment override",
        )

    def clear_age_verification(self, request, queryset):
        self._apply(
            request,
            queryset.filter(age_verified_at__isnull=False),
            {"age_verified_at": None, "verified_birth_date": None},
            "Revoked adult age verification",
        )

    def clear_identity_verification(self, request, queryset):
        self._record(
            request,
            queryset.filter(identity_verified_at__isnull=False),
            "identity_verified_at",
            None,
            "Revoked identity verification",
        )


class MediaReviewAdmin(admin.ModelAdmin):
    review_name = ""

    def get_queryset(self, request):
        return super().get_queryset(request).filter(
            profile__trashed_at__isnull=True, profile__owner__trashed_at__isnull=True,
        )

    def get_model_perms(self, request):
        return {}

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        return [
            path(
                "<uuid:pk>/preview/",
                self.admin_site.admin_view(require_safe(self.preview_file)),
                name=f"{self.review_name}-preview",
            ),
            path(
                "<uuid:pk>/review/",
                self.admin_site.admin_view(require_POST(self.review)),
                name=f"{self.review_name}-review",
            ),
            *super().get_urls(),
        ]

    def changelist_view(self, request, extra_context=None):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        return redirect("admin:profiles_profile_changelist")

    def change_view(self, request, object_id, form_url="", extra_context=None):
        item = self.get_object(request, object_id)
        if not self.has_view_or_change_permission(request, item):
            raise PermissionDenied
        if item is None:
            raise Http404
        return self.profile_redirect(item)

    @transaction.atomic
    def review(self, request, pk):
        queryset = self.get_queryset(request).select_related(None).select_for_update()
        item = get_object_or_404(queryset, pk=pk)
        if not self.has_change_permission(request, item):
            raise PermissionDenied
        status = request.POST.get("status")
        if status not in {ProfileVideo.Status.APPROVED, ProfileVideo.Status.REJECTED}:
            raise PermissionDenied
        if status == ProfileVideo.Status.APPROVED:
            from .private_media import read_media

            read_media(item)
        if item.status != status:
            item.status = status
            item.save(update_fields=["status"])
            self.log_change(request, item, item.get_status_display())
        if request.headers.get("Accept") == "application/json":
            return JsonResponse(
                {"status": item.status, "label": item.get_status_display()}
            )
        return self.profile_redirect(item)

    def profile_redirect(self, item):
        url = reverse("admin:profiles_profile_changelist")
        return redirect(f"{url}?id__exact={item.profile_id}")


@admin.register(ProfileReview)
class ProfileReviewAdmin(admin.ModelAdmin):
    change_list_template = "admin/review_list.html"
    list_filter = ("rating", "status", "created_at")
    list_display = ("profile", "rating", "status", "created_at")
    search_fields = ("profile__display_name", "comment")
    ordering = ("status", "-created_at")
    fields = ("profile", "author", "rating", "comment", "created_at", "status")
    readonly_fields = ("profile", "author", "rating", "comment", "created_at")

    def has_add_permission(self, request):
        return False


@admin.register(ContentReport)
class ReportAdmin(admin.ModelAdmin):
    actions = None
    change_list_template = "admin/report_change_list.html"
    list_display = ("profile", "reason", "status", "created_at")
    list_filter = ("scope", "reason", "status", "held", "created_at")
    column_labels = {"profile": "Listing", "created_at": "Received · EAT"}
    search_fields = ("profile__display_name", "agency__name", "person__display_name", "details")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("profile", "agency", "person")
            .alias(
                archive_rank=models.Case(
                    models.When(status__in=ContentReport.OPEN_STATUSES, then=0),
                    default=1,
                ),
                priority_rank=models.Case(
                    models.When(
                        status__in=ContentReport.OPEN_STATUSES,
                        reason__in=ContentReport.PRIORITY_REASONS,
                        then=0,
                    ),
                    default=1,
                ),
            )
            .order_by("archive_rank", "priority_rank", "-created_at", "-pk")
        )

    def changelist_view(self, request, extra_context=None):
        parameters = request.GET.copy()
        for name in ("status__exact", "reason__exact"):
            if name in parameters and not parameters[name]:
                del parameters[name]
        request.GET = parameters
        return super().changelist_view(
            request,
            {
                "title": "Reports",
                "report_statuses": ContentReport.Status.choices,
                "report_reasons": ContentReport.Reason.choices,
                "selected_status": parameters.get("status__exact"),
                "selected_reason": parameters.get("reason__exact"),
                "selected_profile": parameters.get("profile__id__exact"),
                **(extra_context or {}),
            },
        )

    def change_view(self, request, object_id, form_url="", extra_context=None):
        report = self.get_object(request, unquote(object_id))
        if report is None:
            raise Http404
        can_review = self.has_change_permission(request, report)
        if not self.has_view_or_change_permission(request, report) or (
            request.method == "POST" and not can_review
        ):
            raise PermissionDenied

        form = None
        if request.method == "POST":
            with transaction.atomic():
                report = get_object_or_404(
                    ContentReport.objects.select_for_update(), pk=report.pk
                )
                form = self.decision_form(report, request.POST)
                if form.is_valid():
                    decision = ContentReportDecision.objects.create(
                        report=report,
                        actor=request.user,
                        actor_label=request.user.get_username(),
                        from_status=report.status,
                        action=form.cleaned_data["action"],
                        to_status=form.cleaned_data["decision"],
                        note=form.cleaned_data["note"],
                    )
                    report.status = decision.to_status
                    match = form.cleaned_data.get("match", {})
                    for field, value in match.items():
                        setattr(report, field, value)
                    if decision.action:
                        report.held = decision.action == "hold"
                    report.save(update_fields=["status", "held", *match])
                    self.log_change(
                        request,
                        report,
                        f"Report decision: {decision.get_to_status_display()}",
                    )
                    self.message_user(
                        request, f"Decision saved. {decision.get_to_status_display()}."
                    )
                    return redirect(request.get_full_path())
        elif can_review:
            form = self.decision_form(report)

        queue_url = reverse("admin:profiles_contentreport_changelist")
        preserved = request.GET.get("_changelist_filters")
        if preserved:
            queue_url += f"?{urlencode(parse_qsl(preserved))}"
        request.current_app = self.admin_site.name
        return TemplateResponse(
            request,
            "admin/report_detail.html",
            {
                **self.admin_site.each_context(request),
                "opts": self.model._meta,
                "title": f"Report #{report.pk}",
                "report": report,
                "events": report.decisions.all(),
                "form": form,
                "queue_url": queue_url,
                **(extra_context or {}),
            },
            status=400 if request.method == "POST" else 200,
        )

    def decision_form(self, report, data=None):
        latest_id = report.decisions.values_list("pk", flat=True).first()
        return ReportDecisionForm(report, latest_id or 0, data)


@admin.register(ProfileVideo)
class ProfileVideoAdmin(MediaReviewAdmin):
    review_name = "profile-video"
    list_display = ("title", "profile", "status")
    search_fields = ("title", "profile__display_name")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("data").select_related("profile")

    def preview_file(self, request, pk):
        video = get_object_or_404(self.get_queryset(request), pk=pk)
        if not self.has_view_or_change_permission(request, video):
            raise PermissionDenied
        return serve_video(request, video)


@admin.register(ProfilePhoto)
class ProfilePhotoAdmin(MediaReviewAdmin):
    review_name = "profile-photo"
    list_display = ("profile", "kind", "status")
    search_fields = ("profile__display_name",)

    def get_queryset(self, request):
        return super().get_queryset(request).defer("data").select_related("profile")

    def preview_file(self, request, pk):
        photo = get_object_or_404(self.get_queryset(request), pk=pk)
        if not self.has_view_or_change_permission(request, photo):
            raise PermissionDenied
        return serve_photo(request, photo)


@admin.register(ListingService)
class ListingServiceAdmin(OwnerSheetAdmin, admin.ModelAdmin):
    change_list_template = "admin/listing_service_change_list.html"
    fields = ("name", "active")
    list_display = ("name", "availability")
    list_filter = ("active",)
    search_fields = ("name",)
    sheet_title = "Services"
    record_name = "service"

    def changelist_view(self, request, extra_context=None):
        if request.GET.get("active__exact") == "":
            request.GET = request.GET.copy()
            del request.GET["active__exact"]
        return super().changelist_view(request, extra_context)

    @admin.display(description="Status", ordering="active")
    def availability(self, obj):
        return format_html(
            '<span class="service-status {}">{}</span>',
            "is-active" if obj.active else "is-inactive",
            "Active" if obj.active else "Inactive",
        )

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == "active":
            kwargs["help_text"] = "Members can choose this service when it is active."
        return super().formfield_for_dbfield(db_field, request, **kwargs)


@admin.register(IntroductionTemplate)
class IntroductionTemplateAdmin(admin.ModelAdmin):
    change_form_template = "admin/listing_introduction_change_form.html"
    fields = ("text",)
    formfield_overrides = {
        models.CharField: {
            "widget": forms.Textarea(attrs={"rows": 5}),
            "help_text": "Used to generate an introduction when a listing has no custom text.",
        }
    }

    def has_add_permission(self, request):
        return not IntroductionTemplate.objects.exists() and super().has_add_permission(
            request
        )

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        existing = IntroductionTemplate.objects.order_by("pk").first()
        if existing:
            return redirect("admin:profiles_introductiontemplate_change", existing.pk)
        return redirect("admin:profiles_introductiontemplate_add")

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        extra = {
            "title": "Introductions",
            "subtitle": None,
            "cancel_url": reverse("admin:index"),
            **(extra_context or {}),
        }
        return super().changeform_view(request, object_id, form_url, extra)
