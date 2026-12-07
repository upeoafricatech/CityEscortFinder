from decimal import Decimal

from django import forms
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

from apps.subscriptions.manual_payment import (
    ManualMembershipPaymentForm,
    manual_membership_rates,
)
from apps.subscriptions.models import MembershipPlan, Subscription
from config.owner_sheet import OwnerSheetAdmin

from .admin_forms import CountryAddForm, CountryForm
from .agency_workflows import change_capacity, roster_limit
from .contact import calling_code_for_country
from .country_places import CountryPlacesAdmin
from .models import AgencyRosterEntry, Area, City, Country, MassageAgency, Region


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
    list_select_related = ("country",)
    search_fields = ("name", "country__name")
    fieldsets = ((None, {"fields": ("name",)}), (None, {"fields": ("country",)}))


@admin.register(City)
class CityAdmin(PlaceEditorAdmin, admin.ModelAdmin):
    sheet_title = "Cities"
    record_name = "city"
    column_labels = {"listed_in_directory": "Listed"}
    list_display = ("name", "region", "listed_in_directory")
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


@admin.register(MassageAgency)
class MassageAgencyAdmin(OwnerSheetAdmin, admin.ModelAdmin):
    change_list_template = "admin/agency_change_list.html"
    sheet_title = "Agencies"
    record_name = "agency"
    list_per_page = 25
    list_display = ("name", "city", "approved")
    list_select_related = ("city__region__country",)
    search_fields = ("name", "city__name", "owner__email")
    autocomplete_fields = ("city",)
    fieldsets = (
        (None, {"fields": ("name", "description", "website")}),
        (None, {"fields": ("city", "publication_consent", "approved")}),
    )

    def save_model(self, request, obj, form, change):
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
                is_live=Exists(MassageAgency.published().filter(pk=OuterRef("pk")))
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
                    ).select_related("profile"),
                    to_attr="current_roster",
                ),
                "capacity_requests__term",
            )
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
        return response

    def get_urls(self):
        return [
            path(
                "<int:pk>/manage/",
                self.admin_site.admin_view(require_POST(self.manage_agency)),
                name="locations_massageagency_manage",
            ),
            *super().get_urls(),
        ]

    @transaction.atomic
    def manage_agency(self, request, pk):
        agency = get_object_or_404(MassageAgency.objects.select_for_update(), pk=pk)
        if not self.has_change_permission(request, agency):
            raise PermissionDenied
        action = request.POST.get("action")
        try:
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
            country_id, now, request.POST, audience=MembershipPlan.Audience.ORGANISATION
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
