from datetime import date

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import models, router
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from config.owner_sheet import OwnerSheetAdmin, OwnerSheetFields

from .finance import listing_target
from .models import MembershipPlan, MembershipRate, MembershipReceipt, Subscription
from .receipt_image import receipt_response, with_method


class OfferScheduleWidget(forms.SplitDateTimeWidget):
    def __init__(self, endpoint):
        super().__init__(
            date_format="%Y-%m-%d",
            time_format="%H:%M:%S",
            date_attrs={"type": "date", "data-offer-date": "", "aria-label": f"Offer {endpoint} date"},
            time_attrs={"type": "time", "step": "1"},
        )


class RateCountryChoice(forms.ModelChoiceField):
    def label_from_instance(self, country):
        return f"{country.name} ({country.currency})"


class RateCountrySelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        if value and hasattr(value, "instance"):
            country = value.instance
            option["attrs"].update({
                "data-country-name": country.name,
                "data-currency": country.currency,
                "data-market-open": str(country.enabled and country.listed_in_directory).lower(),
            })
        return option


class MembershipRateInline(OwnerSheetFields, admin.TabularInline):
    model = MembershipRate
    can_delete = False
    verbose_name = "country rate"
    verbose_name_plural = "Country rates"
    fields = ("country", "duration_days", "amount", "published", "archived")
    extra = 0
    ordering = ("country__name", "duration_days")

    class form(forms.ModelForm):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            if self.instance.pk:
                self.fields["country"].disabled = True
                self.fields["duration_days"].disabled = True

        class Meta:
            labels = {"duration_days": "Days", "published": "Include rate", "archived": "In trash"}
            widgets = {
                "country": RateCountrySelect(attrs={"aria-label": "Country"}),
                "duration_days": forms.NumberInput(
                    attrs={"aria-label": "Duration in days"}
                ),
                "amount": forms.NumberInput(
                    attrs={"aria-label": "Amount in country currency"}
                ),
                "published": forms.CheckboxInput(attrs={"aria-label": "Include rate"}),
                "archived": forms.CheckboxInput(attrs={"aria-label": "Move rate to trash or restore it"}),
            }

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "country":
            kwargs["form_class"] = RateCountryChoice
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class PlanStateFilter(admin.SimpleListFilter):
    title = "Plan status"
    parameter_name = "state"

    def lookups(self, request, model_admin):
        return (("published", "Published"), ("draft", "Draft"), ("trash", "Trash"))

    def queryset(self, request, queryset):
        plans = queryset.filter(archived=self.value() == "trash")
        if self.value() in {"published", "draft"}:
            return plans.filter(published=self.value() == "published")
        return plans

    def choices(self, changelist):
        for choice in super().choices(changelist):
            yield {**choice, "display": "All plans" if choice["display"] == "All" else choice["display"]}


@admin.register(MembershipPlan)
class MembershipPlanAdmin(OwnerSheetAdmin, admin.ModelAdmin):
    sheet_title = "Plans"
    record_name = "plan"
    change_list_template = "admin/plan_change_list.html"
    change_form_template = "admin/plan_change_form.html"
    list_display = (
        "name",
        "eligible_rates",
        "audience",
        "display_order",
        "featured",
        "publication_status",
    )
    column_labels = {"name": "Plan", "display_order": "Order"}
    search_fields = ("name", "summary", "slug")
    list_filter = (PlanStateFilter, "audience", "featured")
    fieldsets = (
        ("Plan details", {"fields": ("name", "summary", "features")}),
        (
            "Display and availability",
            {"fields": (("directory_tier", "audience"), ("display_order", "accent"), "featured")},
        ),
        (
            "Scheduled offer",
            {
                "fields": (("offer_title", "discount_percent"), ("offer_starts_at", "offer_ends_at")),
                "description": "The discount applies to this plan’s active rates. The announcement appears on the Pricing page.",
                "classes": ("offer-schedule",),
            },
        ),
    )
    inlines = [MembershipRateInline]

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        return [
            path(
                "<int:pk>/retention/",
                self.admin_site.admin_view(require_POST(self.change_retention)),
                name="subscriptions_membershipplan_retention",
            ),
            *super().get_urls(),
        ]

    def change_retention(self, request, pk):
        plan = get_object_or_404(self.get_queryset(request), pk=pk)
        if not self.has_change_permission(request, plan):
            raise PermissionDenied
        restore = request.POST.get("_restore_plan") == "1"
        archived = not restore
        if plan.archived != archived:
            plan.archived = archived
            plan.save(update_fields=["archived"])
            message = "Restored from trash." if restore else "Moved to trash."
            self.log_change(request, plan, message)
            self.message_user(request, message, messages.SUCCESS)
        return redirect(self.admin_url("changelist") + ("?state=trash" if restore else ""))

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        if isinstance(response, TemplateResponse) and "cl" in response.context_data:
            cl = response.context_data["cl"]
            spec = next(item for item in cl.filter_specs if isinstance(item, PlanStateFilter))
            context = response.context_data
            context["plan_states"] = list(spec.choices(cl))
            context["local_pricing_preview"] = settings.DEBUG and settings.PRICING_PREVIEW and not self.get_queryset(request).filter(
                archived=False, published=True, eligible_count__gt=0
            ).exists()
            context["soft_delete"] = True
            for obj, actions in zip(cl.result_list, context["row_actions"], strict=True):
                if actions["edit_url"]:
                    url = reverse("admin:subscriptions_membershipplan_retention", args=[obj.pk])
                    actions["restore_url" if obj.archived else "delete_url"] = url
            context["show_delete"] = any(actions["delete_url"] for actions in context["row_actions"])
        return response

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            eligible_count=models.Count("rates", filter=models.Q(
                rates__published=True, rates__archived=False, rates__country__enabled=True,
                rates__country__listed_in_directory=True,
            )),
            rate_count=models.Count("rates", filter=models.Q(rates__archived=False)),
        )

    @admin.display(description="Eligible rates", ordering="eligible_count")
    def eligible_rates(self, obj):
        return f"{obj.eligible_count} of {obj.rate_count}"

    def save_model(self, request, obj, form, change):
        if "_publish" in request.POST and not obj.archived:
            obj.published = True
        elif "_draft" in request.POST:
            obj.published = False
        super().save_model(request, obj, form, change)

    @admin.display(description="Status", ordering="published")
    def publication_status(self, obj):
        state = (
            "In trash" if obj.archived else "Published" if obj.published else "Draft"
        )
        return format_html(
            '<span class="plan-state" data-published="{}">{}</span>',
            "true" if state == "Published" else "false",
            state,
        )

    class form(forms.ModelForm):
        features = forms.CharField(
            required=False,
            widget=forms.Textarea(attrs={"rows": 5}),
            help_text="Up to 12 features, in display order. Enter one per line.",
        )

        class Meta:
            labels = {"directory_tier": "Tier", "display_order": "Order", "accent": "Card colour"}
            widgets = {
                "summary": forms.Textarea(attrs={"rows": 3}),
                "offer_starts_at": OfferScheduleWidget("start"),
                "offer_ends_at": OfferScheduleWidget("end"),
            }

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            if self.instance.pk:
                self.initial["features"] = "\n".join(self.instance.display_features)

        def clean_features(self):
            items = [line.strip() for line in self.cleaned_data["features"].splitlines() if line.strip()]
            if len(items) > 12 or any(len(line) > 160 for line in items):
                raise forms.ValidationError("Use up to 12 features of 160 characters each.")
            return list(dict.fromkeys(items))

        def clean(self):
            values = super().clean()
            if self.instance.pk and "audience" in self.changed_data and (
                self.instance.subscription_set.exists() or self.instance.rates.filter(listingonboarding__isnull=False).exists()
            ):
                self.add_error("audience", "Create a new plan to change the audience of a plan already in use.")
            percent, start, end = (values.get(key) for key in ("discount_percent", "offer_starts_at", "offer_ends_at"))
            if percent and (not start or not end or start >= end):
                self.add_error("offer_ends_at", "Set an offer end after its start.")
            return values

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


class ReceiptStatusFilter(admin.SimpleListFilter):
    title = "Payment status"
    parameter_name = "state"

    def lookups(self, request, model_admin):
        return (("paid", "Paid"), ("partial", "Partially refunded"), ("refunded", "Refunded"), ("sandbox", "Sandbox"))

    def queryset(self, request, queryset):
        if self.value() in dict(self.lookup_choices):
            return queryset.filter(payment_state=self.value())
        return queryset


class RecordColumns(admin.ListFilter):
    title = "Record filters"

    def __init__(self, request, params, model, model_admin):
        super().__init__(request, params, model, model_admin)
        self.prefix = "subscription__" if model is MembershipReceipt else ""
        self.dates = {"paid": "paid_at"} if self.prefix else {
            "joined": "subscribed_at", "starts": "starts_at", "ends": "ends_at",
        }
        for key in self.expected_parameters():
            if key in params:
                self.used_parameters[key] = params.pop(key)[-1]

    def expected_parameters(self):
        return ["market", "ledger", "term", "tier", "audience", *[f"{key}_{bound}" for key in self.dates for bound in ("from", "to")]]

    def has_output(self):
        return True

    def choices(self, changelist):
        return ()

    def queryset(self, request, queryset):
        values = self.used_parameters
        plan = self.prefix + "plan__"
        if values.get("market"):
            queryset = queryset.filter(**{self.prefix + "country_id": values["market"]})
        if self.prefix and values.get("ledger") == "collected":
            queryset = queryset.exclude(payment_state="sandbox").filter(currency=models.F("subscription__country__currency"))
        if self.prefix and values.get("term"):
            term = values["term"]
            if not term.isascii() or not term.isdigit() or len(term) > 6:
                return queryset.none()
            queryset = queryset.filter(term_days=int(term))
        if values.get("tier") == "__unassigned__":
            queryset = queryset.filter(**{self.prefix + "plan__isnull": True})
        elif values.get("tier"):
            queryset = queryset.filter(**{plan + "slug": values["tier"]})
        if values.get("audience"):
            audience = values["audience"]
            match = models.Q(**{plan + "audience": audience})
            # Match listing_target for historical terms without a plan.
            if audience in MembershipPlan.Audience.values:
                agency = audience == "organisation"
                match |= models.Q(**{
                    self.prefix + "plan__isnull": True,
                    self.prefix + "owner__massageagency__isnull": not agency,
                    self.prefix + "owner__profile__isnull": agency,
                })
            queryset = queryset.filter(match)
        for key, field in self.dates.items():
            start, end = values.get(key + "_from"), values.get(key + "_to")
            try:
                if start and end and date.fromisoformat(start) > date.fromisoformat(end):
                    raise ValueError
                for value, op in ((start, "gte"), (end, "lte")):
                    if value:
                        queryset = queryset.filter(**{field + "__date__" + op: date.fromisoformat(value)})
            except ValueError:
                messages.error(request, "Choose a valid date range in Nairobi time.")
                return queryset.none()
        return queryset


class FinanceRecordsAdmin(OwnerSheetAdmin, admin.ModelAdmin):
    change_list_template = "admin/finance_records.html"
    list_per_page = 25

    def get_queryset(self, request):
        prefix = "subscription__" if self.model is MembershipReceipt else ""
        return super().get_queryset(request).annotate(
            listing_name=models.Case(
                models.When(**{prefix + "plan__audience": "organisation"},
                            then=models.F(prefix + "owner__massageagency__name")),
                default=models.F(prefix + "owner__profile__display_name"),
                output_field=models.CharField(),
            ),
        )

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        if not isinstance(response, TemplateResponse) or "cl" not in response.context_data:
            return response
        cl = response.context_data["cl"]
        receipts = self.model is MembershipReceipt
        for row in cl.result_list:
            term = row.subscription if receipts else row
            row.kind, row.listing, row.target = listing_target(term.owner, term.plan)
            row.package = term.plan
            row.payment_record = row if receipts else getattr(row, "receipt", None)
            row.detail_url = self.admin_url("change", row)
        if receipts:
            totals = cl.queryset.exclude(payment_state="sandbox").order_by("currency").values("currency").annotate(
                gross=models.Sum("amount"), refunds=models.Sum("refunded_amount"),
                net=models.Sum(models.F("amount") - models.F("refunded_amount")),
            )
            response.context_data["totals"] = list(totals)
        else:
            response.context_data["counts"] = cl.queryset.aggregate(**{
                state: models.Count("pk", filter=models.Q(term_state=state))
                for state in ("active", "scheduled", "pending", "expired")
            })
        response.context_data.update(
            tab="receipts" if receipts else "subscriptions",
            states=cl.filter_specs[0].lookup_choices,
            zone="EAT", q=cl.query, tiers=MembershipPlan.objects.all(),
            amount_order="3" if receipts else "8",
            sorts=[(str(index), label) for index, label in enumerate(
                ("Reference", "Account", "Currency", "Amount", "Payment date") if receipts else
                ("Account", "Country", "Plan", "Status", "Subscribed", "Starts", "Ends", "Payment")
            )],
        )
        return response


@admin.register(Subscription)
class SubscriptionAdmin(FinanceRecordsAdmin):
    sheet_title = "Subscriptions"
    record_name = "subscription"
    change_form_template = "admin/subscription_change_form.html"
    list_display = ("owner", "country", "plan", "effective_status", "subscribed_on", "term_starts", "term_ends", "payment", "receipt_amount")
    column_labels = {"owner": "Account"}
    list_select_related = ("owner__profile", "owner__massageagency", "country", "plan", "receipt")
    search_fields = ("listing_name", "owner__email", "country__name", "plan__name", "receipt__reference",
                     "agencycapacityrequest__payment_reference")
    list_filter = (SubscriptionStatusFilter, RecordColumns)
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

    @admin.display(description="Effective status", ordering="term_state")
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

    @admin.display(ordering="receipt__amount")
    def receipt_amount(self, obj):
        return obj.receipt.amount if hasattr(obj, "receipt") else None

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
                ("Subscription term", {"fields": ("owner", "country", "plan", "term_starts", "term_ends")}),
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
        if obj and obj.owner_id is None:
            return False
        return user.is_active and user.is_staff and user.is_superuser

    def get_readonly_fields(self, request, obj=None):
        return ("owner", "country", "plan", "term_starts", "term_ends", "effective_status", "payment") if obj else ()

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

    def change_view(self, request, object_id, form_url="", extra_context=None):
        term = self.get_object(request, object_id)
        if term:
            kind, name, url = listing_target(term.owner, term.plan)
            extra_context = {
                **(extra_context or {}), "listing_label": f"{kind} · {name}", "listing_url": url,
                "capacity_payments": term.agencycapacityrequest_set.filter(status="paid").order_by("-paid_at"),
            }
        return super().change_view(request, object_id, form_url, extra_context)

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
class MembershipReceiptAdmin(FinanceRecordsAdmin):
    change_form_template = "admin/finance_receipt.html"
    list_filter = (ReceiptStatusFilter, RecordColumns)

    def get_urls(self):
        return [path("<int:pk>/png/", self.admin_site.admin_view(self.image),
                     name="receipt_image"), *super().get_urls()]

    def image(self, request, pk):
        receipt = get_object_or_404(self.get_queryset(request), pk=pk)
        if not self.has_view_permission(request, receipt):
            raise PermissionDenied
        return receipt_response(receipt)

    def get_queryset(self, request):
        return with_method(super().get_queryset(request)).annotate(
            payment_state=models.Case(
                models.When(reference__startswith="DARAJA-SBX-", then=models.Value("sandbox")),
                models.When(refunded_amount=models.F("amount"), then=models.Value("refunded")),
                models.When(refunded_amount__gt=0, then=models.Value("partial")),
                default=models.Value("paid"),
            ),
        )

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
    list_select_related = ("subscription__owner__profile", "subscription__owner__massageagency",
                           "subscription__plan", "subscription__country")
    search_fields = ("listing_name", "reference", "subscription__owner__email", "subscription__plan__name")
    autocomplete_fields = ("subscription",)
    readonly_fields = ("currency",)

    @admin.display(description="Subscription", ordering="subscription__owner__email")
    def subscription_label(self, obj):
        if not obj.subscription.owner_id:
            return "Deleted account"
        kind, name, target = listing_target(obj.subscription.owner, obj.subscription.plan)
        return format_html('<a href="{}">{} · {}</a><br>{} · {}', target, name, kind,
                           obj.subscription.owner.email, obj.subscription.country.code)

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
                            "refunded_amount",
                            "refunded_at",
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
