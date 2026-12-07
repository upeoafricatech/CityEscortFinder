from django import forms
from django.contrib import admin
from django.db import models, router
from django.forms.formsets import DELETION_FIELD_NAME
from django.forms.models import BaseInlineFormSet
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.text import slugify

from config.owner_sheet import OwnerSheetAdmin, OwnerSheetFields

from .models import MembershipPlan, MembershipRate, MembershipReceipt, Subscription


class RateCountryChoice(forms.ModelChoiceField):
    def label_from_instance(self, country):
        return f"{country.name} ({country.currency})"


class MembershipRateFormSet(BaseInlineFormSet):
    def add_fields(self, form, index):
        super().add_fields(form, index)
        if DELETION_FIELD_NAME in form.fields:
            form.fields[DELETION_FIELD_NAME].widget.attrs["aria-label"] = (
                "Remove rate on save"
            )


class MembershipRateInline(OwnerSheetFields, admin.TabularInline):
    model = MembershipRate
    formset = MembershipRateFormSet
    verbose_name = "country rate"
    verbose_name_plural = "Country rates"
    fields = ("country", "duration_days", "amount", "published")
    extra = 0
    ordering = ("country__name", "duration_days")

    class form(forms.ModelForm):
        class Meta:
            labels = {"duration_days": "Days"}
            widgets = {
                "country": forms.Select(attrs={"aria-label": "Country"}),
                "duration_days": forms.NumberInput(
                    attrs={"aria-label": "Duration in days"}
                ),
                "amount": forms.NumberInput(
                    attrs={"aria-label": "Amount in country currency"}
                ),
                "published": forms.CheckboxInput(attrs={"aria-label": "Publish rate"}),
            }

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "country":
            kwargs["form_class"] = RateCountryChoice
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(MembershipPlan)
class MembershipPlanAdmin(OwnerSheetAdmin, admin.ModelAdmin):
    sheet_title = "Plans"
    record_name = "plan"
    change_list_template = "admin/plan_change_list.html"
    change_form_template = "admin/plan_change_form.html"
    list_display = (
        "name",
        "directory_tier",
        "audience",
        "display_order",
        "featured",
        "publication_status",
    )
    column_labels = {"directory_tier": "Tier", "display_order": "Order"}
    search_fields = ("name", "summary", "slug")
    fieldsets = (
        (None, {"fields": ("name", "summary")}),
        (
            None,
            {
                "fields": (
                    ("directory_tier", "audience"),
                    "display_order",
                    ("featured", "published", "archived"),
                )
            },
        ),
    )
    inlines = [MembershipRateInline]

    @admin.display(description="Published", ordering="published")
    def publication_status(self, obj):
        state = (
            "Archived" if obj.archived else "Published" if obj.published else "Draft"
        )
        return format_html(
            '<span class="plan-state" data-published="{}">{}</span>',
            "true" if state == "Published" else "false",
            state,
        )

    class form(forms.ModelForm):
        class Meta:
            labels = {"directory_tier": "Tier", "display_order": "Order"}
            widgets = {"summary": forms.Textarea(attrs={"rows": 3})}

        def clean_name(self):
            name = self.cleaned_data["name"]
            if self.instance._state.adding:
                slug_limit = MembershipPlan._meta.get_field("slug").max_length
                slug = slugify(name)[:slug_limit].rstrip("-")
                plans = MembershipPlan.objects.using(
                    router.db_for_write(MembershipPlan)
                )
                if not slug or plans.filter(slug=slug).exists():
                    raise forms.ValidationError(
                        "Choose a distinct name that can be used in a plan address."
                    )
                self.instance.slug = slug
            return name


class SubscriptionStatusFilter(admin.SimpleListFilter):
    title = "Status"
    parameter_name = "state"
    other = (Subscription.Status.CANCELLED, Subscription.Status.FAILED, Subscription.Status.REFUNDED, Subscription.Status.SUSPENDED)

    def lookups(self, request, model_admin):
        return (
            ("active", "Active"), ("pending", "Pending"), ("scheduled", "Scheduled"),
            ("expired", "Expired"), ("other", "Other"),
        )

    def queryset(self, request, queryset):
        if self.value() == "other":
            return queryset.filter(term_state__in=self.other)
        if self.value() in {"active", "pending", "scheduled", "expired"}:
            return queryset.filter(term_state=self.value())
        return queryset


@admin.register(Subscription)
class SubscriptionAdmin(OwnerSheetAdmin, admin.ModelAdmin):
    sheet_title = "Subscriptions"
    record_name = "subscription"
    change_list_template = "admin/subscription_change_list.html"
    change_form_template = "admin/subscription_change_form.html"
    list_display = ("owner", "country", "plan", "effective_status", "subscribed_on", "term_starts", "term_ends", "payment")
    column_labels = {"owner": "Account"}
    list_select_related = ("owner", "country", "plan", "receipt")
    search_fields = ("owner__email", "country__name", "plan__name", "receipt__reference")
    list_filter = (SubscriptionStatusFilter,)
    ordering = ("-created_at", "-pk")
    fieldsets = (
        ("Subscription term", {"fields": ("owner", ("country", "plan"), ("starts_at", "ends_at"))}),
        ("Status", {"fields": ("status",)}),
    )

    def get_queryset(self, request):
        now = timezone.now()
        previous = Subscription.objects.filter(
            owner_id=models.OuterRef("owner_id"), country_id=models.OuterRef("country_id"),
            ends_at=models.OuterRef("starts_at"), receipt__isnull=False,
        )
        return super().get_queryset(request).annotate(
            term_state=models.Case(
                models.When(status=Subscription.Status.ACTIVE, ends_at__lte=now, then=models.Value("expired")),
                models.When(status=Subscription.Status.ACTIVE, starts_at__gt=now, then=models.Value("scheduled")),
                default=models.F("status"),
            ),
            paid_renewal=models.Exists(previous),
            subscribed_at=models.functions.Coalesce("receipt__paid_at", "created_at"),
        )

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        if isinstance(response, TemplateResponse) and "cl" in response.context_data:
            cl = response.context_data["cl"]
            spec = next(item for item in cl.filter_specs if isinstance(item, SubscriptionStatusFilter))
            response.context_data["subscription_states"] = list(spec.choices(cl))
        return response

    @admin.display(description="Status", ordering="term_state")
    def effective_status(self, obj):
        return format_html(
            '<span class="subscription-state" data-state="{}">{}</span>',
            obj.term_state, obj.term_state.capitalize(),
        )

    @staticmethod
    def _term_date(value):
        local = timezone.localtime(value)
        return format_html(
            '<time datetime="{}">{}<small>{}</small></time>',
            local.isoformat(), local.strftime("%d %b %Y"), local.strftime("%H:%M %Z"),
        )

    @admin.display(description="Subscribed", ordering="subscribed_at")
    def subscribed_on(self, obj):
        return format_html(
            '{}<small>{}</small>',
            self._term_date(obj.subscribed_at),
            "Paid" if getattr(obj, "receipt", None) else "Recorded",
        )

    @admin.display(description="Starts", ordering="starts_at")
    def term_starts(self, obj):
        return self._term_date(obj.starts_at)

    @admin.display(description="Ends", ordering="ends_at")
    def term_ends(self, obj):
        return self._term_date(obj.ends_at)

    @admin.display(description="Payment", ordering="receipt__paid_at", empty_value="—")
    def payment(self, obj):
        receipt = getattr(obj, "receipt", None)
        if receipt is None:
            return None
        return format_html(
            '<span class="subscription-payment">{} {}<small><a href="{}">{}</a>{}</small></span>',
            receipt.currency, receipt.amount,
            reverse("admin:subscriptions_membershipreceipt_change", args=[receipt.pk]),
            receipt.reference, " · Renewal" if obj.paid_renewal else "",
        )

    def get_fieldsets(self, request, obj=None):
        if obj:
            return (
                self.fieldsets[0],
                ("Status and payment", {"fields": ("status", "effective_status", "payment")}),
            )
        return self.fieldsets

    class form(forms.ModelForm):
        class Meta:
            model = Subscription
            fields = "__all__"

        def clean(self):
            values = super().clean()
            starts, ends = values.get("starts_at"), values.get("ends_at")
            if starts and ends and ends <= starts:
                self.add_error("ends_at", "Choose an end time after the start time.")
            if self.instance._state.adding:
                plan = values.get("plan")
                country = values.get("country")
                if (
                    not plan
                    or plan.archived
                    or plan.audience != MembershipPlan.Audience.INDIVIDUAL
                ):
                    self.add_error(
                        "plan", "Choose a current individual membership plan."
                    )
                elif country and not plan.rates.filter(country=country).exists():
                    self.add_error("plan", "Choose a plan with a rate in this market.")
            return values

    def has_add_permission(self, request):
        return self.has_change_permission(request)

    def has_change_permission(self, request, obj=None):
        user = request.user
        return user.is_active and user.is_staff and user.is_superuser

    def get_readonly_fields(self, request, obj=None):
        return ("owner", "country", "plan", "starts_at", "ends_at", "effective_status", "payment") if obj else ()

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        for name, label in (("starts_at", "Starts"), ("ends_at", "Ends")):
            if name not in form.base_fields:
                continue
            form.base_fields[name].label = label
            form.base_fields[name].widget = forms.SplitDateTimeWidget(
                date_format="%Y-%m-%d", time_format="%H:%M",
                date_attrs={"type": "date", "aria-label": f"{label} date"},
                time_attrs={"type": "time", "aria-label": f"{label} time"},
            )
        return form

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "plan":
            kwargs["queryset"] = MembershipPlan.objects.filter(
                archived=False, audience=MembershipPlan.Audience.INDIVIDUAL,
            )
        elif db_field.name == "owner":
            kwargs["queryset"] = db_field.remote_field.model.objects.filter(trashed_at__isnull=True).order_by("email")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MembershipReceipt)
class MembershipReceiptAdmin(OwnerSheetAdmin, admin.ModelAdmin):
    sheet_title = "Receipts"
    record_name = "receipt"
    list_display = (
        "reference",
        "subscription_label",
        "currency",
        "amount",
        "paid_at",
    )
    column_labels = {"paid_at": "Paid"}
    list_select_related = ("subscription__owner", "subscription__country")
    search_fields = ("reference", "subscription__owner__email")
    autocomplete_fields = ("subscription",)
    readonly_fields = ("currency",)

    @admin.display(description="Subscription", ordering="subscription__owner__email")
    def subscription_label(self, obj):
        return f"{obj.subscription.owner} · {obj.subscription.country.code}"

    class form(forms.ModelForm):
        class Meta:
            model = MembershipReceipt
            fields = "__all__"

        def clean_paid_at(self):
            paid_at = self.cleaned_data["paid_at"]
            if paid_at > timezone.now():
                raise forms.ValidationError("Enter the time payment was received.")
            return paid_at

    def get_fieldsets(self, request, obj=None):
        fields = ("reference", "subscription", "amount", "paid_at", "term_days")
        if obj:
            return (
                (
                    None,
                    {
                        "fields": (
                            "reference",
                            "subscription_label",
                            "currency",
                            *fields[2:],
                        )
                    },
                ),
            )
        return ((None, {"fields": fields[:3]}), (None, {"fields": fields[3:]}))

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
