"""Default-deny access to both built-in and custom console views."""
from django.conf import settings
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.utils.deprecation import MiddlewareMixin

from .staff_access import console_role

PERMISSIONS = {
    "moderator": {"profiles": ("contentreport", "profilephoto", "profilevideo")},
    "content": {"announcements": ("announcement",)},
    "finance": {"subscriptions": ("membershipreceipt", "subscription")},
}


def assign_permissions(user, role):
    grants = []
    for app, models in PERMISSIONS.get(role, {}).items():
        actions = ("view",) if role == "finance" else ("view", "change")
        if role == "content":
            actions += ("add",)
        grants.extend(Permission.objects.filter(
            content_type__app_label=app,
            codename__in=[f"{action}_{model}" for model in models for action in actions],
        ))
    user.user_permissions.set(grants)


HOME = {
    "finance": "admin:finance",
    "content": "admin:announcements_announcement_changelist",
    "audit": "admin:activity-log",
    "support": "admin:member-assistance",
    "moderator": "admin:review-desk",
    "verifier": "admin:review-desk",
}
COMMON = {"index", "login", "logout", "password_change", "password_change_done", "jsi18n", "settings-asset"}
ROUTES = {
    "finance": {"finance", "receipt_image", "subscriptions_membershipreceipt_changelist", "subscriptions_membershipreceipt_change",
                "subscriptions_subscription_changelist", "subscriptions_subscription_change"},
    "content": {"announcements_announcement_changelist", "announcements_announcement_change",
                "announcements_announcement_add", "announcement-publish"},
    "audit": {"activity-log"},
    "support": {"member-assistance"},
    "verifier": {"review-desk"},
    "moderator": {"review-desk", "profiles_contentreport_changelist", "profiles_contentreport_change",
                  "profile-photo-preview", "profile-video-preview", "profile-review-edit", "desk-media"},
}


class ConsolePolicy(MiddlewareMixin):
    def process_view(self, request, view, args, kwargs):
        if not request.path_info.startswith("/admin/") or not request.user.is_authenticated:
            return
        from django.contrib import admin
        from django.contrib.auth import logout
        from django.shortcuts import redirect

        match = request.resolver_match
        if not admin.site.has_permission(request):
            if settings.CONSOLE_MFA and request.user.is_staff:
                logout(request)
                return redirect("admin:login")
            return
        role = console_role(request.user)
        if role == "admin":
            return
        if match.view_name in {"owner-session", "owner-brand-asset", "console-factor"} or request.path_info in {
            "/admin/sw.js", "/admin/manifest.webmanifest"
        }:
            return
        if match.namespace != "admin" or match.url_name not in COMMON | ROUTES.get(role, set()):
            raise PermissionDenied
        if match.url_name in {"activity-log", "subscriptions_membershipreceipt_change",
                              "subscriptions_subscription_change", "subscriptions_subscription_changelist",
                              "subscriptions_membershipreceipt_changelist"} and request.method not in {"GET", "HEAD"}:
            raise PermissionDenied
        if match.url_name == "finance" and (
            request.GET.get("tab", "payments") not in {"payments", "stk", "unpaid"}
            or (request.method == "POST" and request.POST.get("action") not in {"confirm", "reject", "reopen", "recheck", "no-debit"})
        ):
            raise PermissionDenied
