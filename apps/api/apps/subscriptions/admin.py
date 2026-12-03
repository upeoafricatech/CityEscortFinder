from django import forms
from django.contrib import admin
from django.utils import timezone

from .models import MembershipPlan, MembershipRate, MembershipReceipt, Subscription


class MembershipRateInline(admin.TabularInline):
    model = MembershipRate
    extra = 0
    ordering = ("country", "duration_days")


@admin.register(MembershipPlan)
class MembershipPlanAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "directory_tier",
        "audience",
        "display_order",
        "featured",
        "published",
        "archived",
    )
    list_filter = ("audience", "published", "archived")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [MembershipRateInline]


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("owner", "country", "plan", "status", "starts_at", "ends_at")
    list_filter = ("country", "plan", "status")
    readonly_fields = ("created_at", "updated_at")
    search_fields = ("owner__email",)

    class form(forms.ModelForm):
        class Meta:
            model = Subscription
            fields = "__all__"

        def clean(self):
            values = super().clean()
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
        if obj:
            return (
                "owner",
                "country",
                "plan",
                "starts_at",
                "ends_at",
                *self.readonly_fields,
            )
        return self.readonly_fields

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MembershipReceipt)
class MembershipReceiptAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "subscription",
        "currency",
        "amount",
        "paid_at",
        "refunded_amount",
    )
    list_filter = ("currency", "paid_at")
    search_fields = ("reference", "subscription__owner__email")
    autocomplete_fields = ("subscription",)
    readonly_fields = ("currency",)

    class form(forms.ModelForm):
        class Meta:
            model = MembershipReceipt
            fields = "__all__"

        def clean(self):
            values = super().clean()
            paid_at = values.get("paid_at") or self.instance.paid_at
            refunded_at = values.get("refunded_at")
            refunded = values.get("refunded_amount")
            amount = values.get("amount") or (
                self.instance.amount if self.instance.pk else None
            )
            if paid_at and paid_at > timezone.now():
                self.add_error("paid_at", "Enter the time payment was received.")
            if refunded_at and (
                not paid_at or not paid_at <= refunded_at <= timezone.now()
            ):
                self.add_error(
                    "refunded_at", "Enter a refund time between payment and now."
                )
            if refunded is not None and (
                bool(refunded) != bool(refunded_at)
                or (amount is not None and refunded > amount)
            ):
                self.add_error(
                    "refunded_amount",
                    "Enter a refund amount and date together. The refund cannot exceed the payment.",
                )
            return values

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return (
                *self.readonly_fields,
                "subscription",
                "reference",
                "amount",
                "paid_at",
                "term_days",
            )
        return self.readonly_fields

    def has_delete_permission(self, request, obj=None):
        return False
