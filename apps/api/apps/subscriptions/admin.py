from django.contrib import admin

from .models import MembershipPlan, MembershipRate, Subscription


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
    )
    list_filter = ("audience", "published")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [MembershipRateInline]


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("owner", "country", "plan", "status", "starts_at", "ends_at")
    list_filter = ("country", "plan", "status")
    readonly_fields = (
        "owner",
        "country",
        "status",
        "starts_at",
        "ends_at",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
