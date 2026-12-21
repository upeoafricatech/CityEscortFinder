from decimal import Decimal

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Prefetch
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path
from django.utils import timezone
from django.utils.html import format_html
from django.views.decorators.http import require_POST
from rest_framework.exceptions import ValidationError

from apps.accounts.models import ListingOnboarding
from apps.subscriptions.manual_payment import (
    ManualMembershipPaymentForm,
    manual_membership_rates,
)
from apps.subscriptions.models import (
    MembershipPlan,
    OfflinePaymentSubmission,
    Subscription,
)
from config.owner_sheet import OverviewScope, OwnerSheetAdmin

from .admin_forms import CountryAddForm, CountryForm
from .agencies import current_checks
from .agency_workflows import (
    active_terms,
    agency_phone,
    change_capacity,
    change_draft_capacity,
    roster_limit,
)
from .contact import calling_code_for_country
from .country_places import CountryPlacesAdmin
from .local_preview import local_entry
from .models import (
    AgencyCapacityRequest,
    AgencyPhoto,
    AgencyRosterEntry,
    AgencyRosterMedia,
    Area,
    City,
    Country,
    MassageAgency,
    Region,
)


class PlaceEditorAdmin(OwnerSheetAdmin):
    def countries_return_url(self, request, obj):
        if obj is None or request.GET.get("from_countries") != "1":
            return None
        country_admin = self.admin_site.get_model_admin(Country)
        if isinstance(obj, Region):
            region, city = obj, None
        else:
            city = obj.city if isinstance(obj, Area) else obj
            region = city.region
        if country_admin.has_view_or_change_permission(request, region.country):
            location = (obj.parent_id or obj.pk) if isinstance(obj, Area) else None
            return country_admin.panel_url(
                region.country, region.pk, city.pk if city else None, location=location
            )
        return None

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        context = {**(extra_context or {})}
        if request.GET.get("from_countries") == "1" and object_id:
            obj = self.get_object(request, object_id)
            context["cancel_url"] = self.countries_return_url(request, obj)
        return super().changeform_view(request, object_id, form_url, context)

    def response_change(self, request, obj):
        return_url = self.countries_return_url(request, obj)
        if return_url and "_save" in request.POST and "_popup" not in request.POST:
            self.message_user(
                request, format_html("{} saved.", obj.name), messages.SUCCESS
            )
            return redirect(return_url)
        return super().response_change(request, obj)


@admin.register(Country)
class CountryAdmin(CountryPlacesAdmin, OwnerSheetAdmin, admin.ModelAdmin):
    change_list_template = "admin/country_change_list.html"
    sheet_title = "Countries"
    record_name = "country"
    column_labels = {"listed_in_directory": "Listed"}
    list_display = ("name", "code", "currency", "listed_in_directory", "enabled")
    search_fields = ("name", "code")
    list_filter = ("currency", "listed_in_directory", "enabled")
    fieldsets = (
        (None, {"fields": ("name", ("code", "calling_code"), "currency")}),
        (None, {"fields": ("listed_in_directory", "enabled")}),
    )

    def get_readonly_fields(self, request, obj=None):
        # The code is the market's primary key and is referenced by other records.
        return ("code", "calling_code") if obj else ()

    @admin.display(description="Phone calling code")
    def calling_code(self, obj):
        return (
            calling_code_for_country(obj.pk)
            or "No calling code assigned in the numbering data"
        )

    def get_form(self, request, obj=None, **kwargs):
        return super().get_form(
            request, obj, form=CountryForm if obj else CountryAddForm, **kwargs
        )

    def get_fieldsets(self, request, obj=None):
        if obj is None:
            return (
                (
                    None,
                    {"fields": ("code", "currency", "listed_in_directory", "enabled")},
                ),
            )
        return super().get_fieldsets(request, obj)

    def save_model(self, request, obj, form, change):
        if change:
            super().save_model(request, obj, form, change)
        else:
            obj.save(force_insert=True)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        context = {**(extra_context or {})}
        if object_id and request.GET.get("from_countries") == "1":
            country = self.get_object(request, object_id)
            if country:
                context.update(
                    title=f"{country.name} settings",
                    subtitle=None,
                    cancel_url=self.settings_return_url(request, country),
                )
        return super().changeform_view(request, object_id, form_url, context)

    def response_change(self, request, obj):
        if (
            request.GET.get("from_countries") == "1"
            and "_save" in request.POST
            and "_popup" not in request.POST
        ):
            self.message_user(
                request, format_html("{} settings saved.", obj.name), messages.SUCCESS
            )
            return redirect(self.settings_return_url(request, obj))
        return super().response_change(request, obj)

    def settings_return_url(self, request, country):
        return self.panel_url(
            country,
            request.GET.get("region"),
            request.GET.get("city"),
            location=request.GET.get("location"),
        )


@admin.register(Region)
class RegionAdmin(PlaceEditorAdmin, admin.ModelAdmin):
    sheet_title = "Regions"
    record_name = "region"
    list_display = ("name", "country")
    list_filter = (("country", admin.RelatedOnlyFieldListFilter),)
    list_select_related = ("country",)
    search_fields = ("name", "country__name")
    fieldsets = ((None, {"fields": ("name",)}), (None, {"fields": ("country",)}))


@admin.register(City)
class CityAdmin(PlaceEditorAdmin, admin.ModelAdmin):
    sheet_title = "Cities"
    record_name = "city"
    column_labels = {"listed_in_directory": "Listed"}
    list_display = ("name", "region", "listed_in_directory")
    list_filter = (("region", admin.RelatedOnlyFieldListFilter), "listed_in_directory")
    list_select_related = ("region__country",)
    search_fields = ("name", "region__name")
    autocomplete_fields = ("region",)
    fieldsets = (
        (None, {"fields": ("name",)}),
        (None, {"fields": ("region", "listed_in_directory")}),
    )


@admin.register(Area)
class AreaAdmin(PlaceEditorAdmin, admin.ModelAdmin):
    sheet_title = "Neighbourhoods"
    record_name = "neighbourhood"
    list_display = ("name", "city", "parent")
    list_filter = (("city", admin.RelatedOnlyFieldListFilter),)
    list_select_related = ("city__region__country", "parent__city")
    search_fields = ("name", "parent__name", "city__name")
    autocomplete_fields = ("city", "parent")
    fieldsets = (
        (None, {"fields": ("name",)}),
        (None, {"fields": ("city", "parent")}),
    )

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "parent":
            kwargs["queryset"] = Area.objects.filter(parent__isnull=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_search_results(self, request, queryset, search_term):
        queryset, duplicates = super().get_search_results(
            request, queryset, search_term
        )
        if (
            request.GET.get("field_name") == "parent"
            and request.GET.get("model_name") == "area"
        ):
            queryset = queryset.filter(parent__isnull=True)
        return queryset, duplicates


class AgencyStatusFilter(admin.SimpleListFilter):
    title = "Status"
    parameter_name = "publication"
    field_path = "approved"

    def lookups(self, request, model_admin):
        return (("live", "Live"), ("private", "Approved · private"),
                ("review", "Awaiting review"), ("consent", "Consent needed"))

    def queryset(self, request, queryset):
        states = {
            "live": {"is_live": True},
            "private": {"is_live": False, "approved": True, "publication_consent": True},
            "review": {"is_live": False, "approved": False, "publication_consent": True},
            "consent": {"is_live": False, "publication_consent": False},
        }
        return queryset.filter(**states.get(self.value(), {}))


class AgencyEditor(forms.ModelForm):
    amenities = forms.MultipleChoiceField(
        choices=[(key, key) for key in MassageAgency.AMENITIES],
        widget=forms.CheckboxSelectMultiple, required=False,
    )

    class Meta:
        model = MassageAgency
        fields = "__all__"
        widgets = {"opening_hours": forms.Textarea(attrs={"rows": 4})}

    def clean(self):
        data = super().clean()
        if (data.get("show_calls") or data.get("show_whatsapp")) and (
            not self.instance.owner_id or not agency_phone(self.instance)
        ):
            raise forms.ValidationError("The agency must save its business number before sharing it.")
        return data


@admin.register(MassageAgency)
class MassageAgencyAdmin(OwnerSheetAdmin, admin.ModelAdmin):
    form = AgencyEditor
    change_form_template = "admin/directory_form.html"

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == "description":
            from django.forms import Textarea
            kwargs["widget"] = Textarea(attrs={"rows": 5})
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    change_list_template = "admin/agency_change_list.html"
    sheet_title = "Agencies"
    record_name = "agency"
    list_per_page = 25
    list_display = ("name", "city", "approved")
    column_labels = {"name": "Agency", "approved": "Status"}
    list_filter = (("city", admin.RelatedOnlyFieldListFilter), AgencyStatusFilter, OverviewScope)
    list_select_related = ("city__region__country",)
    search_fields = ("name", "city__name", "owner__email")
    autocomplete_fields = ("city",)
    fieldsets = (
        ("Agency details", {"fields": ("name", "description", "website")}),
        ("Hours & amenities", {"fields": ("opening_hours", "amenities")}),
        ("Public contact", {"fields": ("business_number", "show_calls", "show_whatsapp")}),
        ("Location & publication", {
            "fields": ("city", "publication_consent", "approved"),
            "description": "Changing the name, description, website or city clears approval for a new review.",
        }),
    )

    readonly_fields = ("business_number",)

    @admin.display(description="Agency number")
    def business_number(self, obj):
        return agency_phone(obj) if obj and obj.owner_id else None

    def save_model(self, request, obj, form, change):
        if change and "city" in form.changed_data:
            obj.show_calls = obj.show_whatsapp = False
        if not obj.publication_consent or (
            change
            and {"name", "description", "website", "city"}.intersection(
                form.changed_data
            )
        ):
            obj.approved = False
        if (
            "city" in form.changed_data
            and obj.area_id
            and obj.area.city_id != obj.city_id
        ):
            obj.area = None
        super().save_model(request, obj, form, change)

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(
                is_live=Exists(MassageAgency.published().filter(pk=OuterRef("pk"))),
                photos_waiting=Exists(AgencyPhoto.objects.filter(agency_id=OuterRef("pk"), status="pending")),
            )
            .select_related("city__region__country", "owner")
        )

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        if isinstance(response, TemplateResponse) and "cl" in response.context_data:
            context = response.context_data
            agencies = list(context["cl"].result_list)
            from django.db.models import prefetch_related_objects

            prefetch_related_objects(
                agencies,
                Prefetch(
                    "roster",
                    queryset=AgencyRosterEntry.objects.exclude(
                        status="removed"
                    ).select_related("profile").prefetch_related(
                        "services", Prefetch("media", queryset=AgencyRosterMedia.objects.defer("data"))
                    ),
                    to_attr="current_roster",
                ),
                "capacity_requests__term",
            )
            if request.user.is_superuser:
                pending = OfflinePaymentSubmission.with_receipt_status().filter(
                rejected_at__isnull=True,
                    owner_id__in=[a.owner_id for a in agencies if a.owner_id],
                    rate__plan__audience="organisation", confirmed=False,
                )
                by_owner = {}
                for payment in pending:
                    by_owner.setdefault(payment.owner_id, []).append(payment)
                for agency in agencies:
                    agency.pending_payments = by_owner.get(agency.owner_id, [])
            for agency in agencies:
                agency.preview_count = sum(row.preview_position is not None for row in agency.current_roster)
                agency.occupied = len(agency.current_roster) - agency.preview_count
                agency.membership_end = active_terms(agency, timezone.now()).order_by("-ends_at").values_list("ends_at", flat=True).first() if agency.owner_id else None
            context["agency_rows"] = [
                (
                    agency,
                    actions,
                    roster_limit(agency),
                    next(iter(agency.capacity_requests.all()), None),
                )
                for agency, actions in zip(agencies, context["row_actions"])
            ]
            rates = (
                manual_membership_rates(MembershipPlan.Audience.ORGANISATION).filter(
                    country_id__in={
                        agency.city.region.country_id
                        for agency in agencies
                        if agency.owner_id
                    }
                )
                if request.user.is_superuser
                else []
            )
            context["agency_payment_rates"] = rates
            if request.user.is_superuser and self.has_change_permission(request):
                context["draft_quotes"] = AgencyCapacityRequest.objects.filter(
                    draft__kind="organisation", draft__owner__is_active=True,
                    draft__agency_city__isnull=False, status__in=["requested", "quoted"],
                ).select_related(
                    "draft__owner", "draft__agency_city__region__country", "draft__rate__plan"
                ).order_by("-status", "created_at")
        return response

    def change_view(self, request, object_id, form_url="", extra_context=None):
        gallery = AgencyPhoto.objects.filter(agency_id=object_id).defer("data") if object_id.isdecimal() else []
        return super().change_view(request, object_id, form_url, {**(extra_context or {}), "photos": gallery})

    def gallery_preview(self, request, pk):
        from apps.profiles.photos import serve_photo

        photo = get_object_or_404(AgencyPhoto.objects.select_related("agency"), pk=pk)
        if not self.has_change_permission(request, photo.agency):
            raise PermissionDenied
        return serve_photo(request, photo)

    def media_preview(self, request, pk):
        from .roster_media import serve_media

        if not request.user.is_superuser or not self.has_change_permission(request):
            raise PermissionDenied
        item = get_object_or_404(
            AgencyRosterMedia, pk=pk, entry__status__in=["review", "active"], entry__profile__isnull=True,
        )
        return serve_media(request, item)

    def get_urls(self):
        return [
            path(
                "gallery/<uuid:pk>/", self.admin_site.admin_view(self.gallery_preview),
                name="agency_gallery_preview",
            ),
            path(
                "roster-media/<uuid:pk>/", self.admin_site.admin_view(self.media_preview),
                name="locations_massageagency_media",
            ),
            path(
                "draft/<int:pk>/quote/",
                self.admin_site.admin_view(require_POST(self.manage_draft_quote)),
                name="locations_massageagency_draft_quote",
            ),
            path(
                "<int:pk>/manage/",
                self.admin_site.admin_view(require_POST(self.manage_agency)),
                name="locations_massageagency_manage",
            ),
            *super().get_urls(),
        ]

    @transaction.atomic
    def manage_draft_quote(self, request, pk):
        if not request.user.is_superuser or not self.has_change_permission(request):
            raise PermissionDenied
        draft = get_object_or_404(
            ListingOnboarding.objects.select_for_update(of=("self",)),
            pk=pk, kind="organisation", owner__is_active=True, agency_city__isnull=False,
        )
        action = request.POST.get("action")
        form = AgencyCapacityAdminForm(request.POST)
        if action not in {"quote", "close"} or not form.is_valid():
            self.message_user(request, "Check the request and quote amount.", messages.ERROR)
        else:
            try:
                capacity = change_draft_capacity(draft, action, form.cleaned_data)
            except ValidationError as error:
                self.message_user(request, " ".join(map(str, error.detail)), messages.ERROR)
            else:
                self.log_change(request, capacity, f"Draft roster request {capacity.pk}: {action}.")
                self.message_user(request, "Roster request updated.", messages.SUCCESS)
        return redirect(self.admin_url("changelist"))

    @transaction.atomic
    def manage_agency(self, request, pk):
        agency = get_object_or_404(MassageAgency.objects.select_for_update(), pk=pk)
        if not self.has_change_permission(request, agency):
            raise PermissionDenied
        action = request.POST.get("action")
        try:
            if action == "gallery":
                if not request.user.is_superuser:
                    raise PermissionDenied
                decision, _, key = request.POST.get("photo_decision", "").partition(":")
                if decision not in {"approved", "rejected"}:
                    raise PermissionDenied
                try:
                    photo_id = AgencyPhoto._meta.pk.to_python(key)
                except DjangoValidationError as exc:
                    raise PermissionDenied from exc
                photo = get_object_or_404(agency.gallery.select_for_update().defer("data"), pk=photo_id)
                if decision == "approved":
                    from apps.profiles.private_media import read_media

                    read_media(photo)
                photo.status = decision
                photo.save(update_fields=["status"])
                self.log_change(request, agency, f"Agency photo {photo.pk} {decision}.")
                self.message_user(request, "Photo review saved.", messages.SUCCESS)
                return redirect(self.admin_url("change", agency))
            if action in {"approve", "unapprove"}:
                if action == "approve" and not agency.publication_consent:
                    raise ValidationError(
                        "Publication consent is required before approval."
                    )
                agency.approved = action == "approve"
                agency.save(update_fields=["approved"])
                self.log_change(
                    request,
                    agency,
                    "Agency approved."
                    if agency.approved
                    else "Agency approval withdrawn.",
                )
            elif action == "review_media":
                if not request.user.is_superuser:
                    raise PermissionDenied
                entry = get_object_or_404(
                    agency.roster.select_for_update().exclude(status="removed"), pk=request.POST.get("entry_id"),
                    profile__isnull=True, revision=request.POST.get("revision"),
                )
                item = get_object_or_404(
                    entry.media.select_for_update().defer("data"), pk=request.POST.get("media_id"),
                    status=request.POST.get("previous"),
                )
                decision = request.POST.get("decision")
                if decision not in AgencyRosterMedia.Status.values:
                    raise ValidationError("Choose a media decision.")
                if decision == "approved" and not local_entry(entry) and not (
                    entry.age_verified and entry.identity_verified and entry.consent_verified and entry.permission_at
                    and current_checks(entry)
                ):
                    raise ValidationError("Save the age, identity and consent checks for this person first.")
                if decision == "approved":
                    from apps.profiles.private_media import read_media

                    read_media(item)
                if decision == "approved" and item.replaces_id:
                    from .roster_media import accept_replacement

                    accept_replacement(item)
                item.status = decision
                item.save(update_fields=["status"])
                self.log_change(request, agency, f"Roster member {entry.pk}, media {item.pk}: {decision}.")
            elif action == "review_roster":
                if not request.user.is_superuser:
                    raise PermissionDenied
                entry = get_object_or_404(
                    agency.roster.select_for_update().exclude(status="removed"), pk=request.POST.get("entry_id"),
                    profile__isnull=True, revision=request.POST.get("revision"),
                )
                if entry.preview_position is not None:
                    raise ValidationError("Local previews cannot be approved.")
                if not settings.PRODUCTION:
                    entry.age_verified = request.POST.get("adult") == "on"
                    entry.identity_verified = request.POST.get("identity") == "on"
                    entry.consent_verified = request.POST.get("consent") == "on"
                if entry.contact_source == "agency" and entry.contact_phone != agency_phone(agency):
                    raise ValidationError("The agency contact changed. Ask the owner to update the entry.")
                if request.POST.get("approve") == "on":
                    if settings.PRODUCTION and not current_checks(entry):
                        raise ValidationError("Complete the independent checks in the review desk first.")
                    if not (entry.age_verified and entry.identity_verified and entry.consent_verified):
                        raise ValidationError("Verify adult age, identity and permission before approval.")
                    entry.status = "active"
                else:
                    entry.status = "review"
                entry.revision += 1
                entry.save()
                from .models import RosterVerification
                if settings.PRODUCTION:
                    RosterVerification.objects.filter(entry=entry, revision=entry.revision-1).update(revision=entry.revision)
                elif entry.status == "active":
                    RosterVerification.objects.update_or_create(entry=entry, defaults={
                        "revision": entry.revision, "checked_at": timezone.now(),
                    })
                self.log_change(request, agency, f"Reviewed roster entry {entry.pk}.")
            elif action == "instructions_sent":
                if not request.user.is_superuser:
                    raise PermissionDenied
                agency.instructions_requested_at = None
                agency.save(update_fields=["instructions_requested_at"])
                self.log_change(request, agency, "Payment instructions handled.")
            elif action in {"quote", "confirm", "close"}:
                if not request.user.is_superuser:
                    raise PermissionDenied
                form = AgencyCapacityAdminForm(request.POST)
                if not form.is_valid():
                    raise ValidationError(
                        "Provide a valid request and, where required, its amount, currency and reference."
                    )
                change_capacity(agency.pk, action, form.cleaned_data)
                self.log_change(
                    request,
                    agency,
                    f"Capacity request {form.cleaned_data['request_id']}: {action}.",
                )
            elif action == "membership":
                if not request.user.is_superuser or not agency.owner_id:
                    raise PermissionDenied
                self.record_agency_membership(request, agency)
            else:
                raise PermissionDenied
        except ValidationError as error:
            self.message_user(
                request, " ".join(str(item) for item in error.detail), messages.ERROR
            )
        except DjangoValidationError as error:
            self.message_user(request, " ".join(error.messages), messages.ERROR)
        except IntegrityError:
            self.message_user(
                request,
                "The record changed while saving. Refresh and try again.",
                messages.ERROR,
            )
        else:
            self.message_user(request, "Agency updated.", messages.SUCCESS)
        return redirect(f"{self.admin_url('changelist')}#agency-{agency.pk}")

    def record_agency_membership(self, request, agency):
        now = timezone.now()
        country_id = agency.city.region.country_id
        form = ManualMembershipPaymentForm(
            country_id, now, request.POST, audience=MembershipPlan.Audience.ORGANISATION,
            owner_id=agency.owner_id,
        )
        if not form.is_valid():
            raise DjangoValidationError(
                [message for errors in form.errors.values() for message in errors]
            )
        last_end = (
            Subscription.objects.filter(
                owner_id=agency.owner_id,
                country_id=country_id,
                plan__audience=MembershipPlan.Audience.ORGANISATION,
                status=Subscription.Status.ACTIVE,
                ends_at__gt=now,
            )
            .order_by("-ends_at")
            .values_list("ends_at", flat=True)
            .first()
        )
        receipt = form.record(agency.owner_id, starts_at=last_end or now)
        agency.instructions_requested_at = None
        agency.save(update_fields=["instructions_requested_at"])
        self.log_change(
            request,
            agency,
            f"Verified agency membership payment, receipt {receipt.pk}.",
        )


class AgencyCapacityAdminForm(forms.Form):
    request_id = forms.IntegerField(min_value=1)
    amount = forms.DecimalField(
        min_value=Decimal("0.01"), max_digits=12, decimal_places=2, required=False
    )
    currency = forms.CharField(max_length=3, required=False)
    reference = forms.CharField(max_length=120, required=False)

    def clean(self):
        data = super().clean()
        action = self.data.get("action")
        if action in {"quote", "confirm"} and data.get("amount") is None:
            raise forms.ValidationError("An amount is required.")
        if action == "confirm" and not (data.get("currency") and data.get("reference")):
            raise forms.ValidationError(
                "The payment currency and reference are required."
            )
        return data
