from posixpath import normpath
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.contrib.admin import AdminSite
from django.contrib.admin.apps import AdminConfig
from django.urls import path, reverse


class OwnerAdminSite(AdminSite):
    site_title = "Management console"
    index_title = "Overview"

    def __init__(self, *args, **kwargs):
        from .staff_access import OwnerAuthenticationForm

        super().__init__(*args, **kwargs)
        self.site_header = settings.APP_NAME
        self.login_form = OwnerAuthenticationForm
        self.login_template = "admin/owner_login.html"

    def login(self, request, extra_context=None):
        from .staff_access import STAFF_SESSION, bootstrap_open, eligible_owner

        if settings.CONSOLE_MFA:
            from .console_auth import sign_in
            return sign_in(request, self)

        signed_out = request.method == "GET" and request.session.pop(
            "owner_console_notice", None
        ) == "signed_out"
        response = super().login(
            request,
            {
                "first_owner": bootstrap_open(request),
                "signed_out": signed_out,
                **(extra_context or {}),
            },
        )
        if (
            request.method == "POST"
            and response.status_code == 302
            and eligible_owner(request.user)
        ):
            request.session.cycle_key()
            request.session[STAFF_SESSION] = str(request.user.pk)
            target = normpath(unquote(urlsplit(response.url).path))
            if target != "/admin" and not target.startswith("/admin/"):
                response["Location"] = reverse("admin:index")
        return response

    def logout(self, request, extra_context=None):
        from django.contrib.auth import logout
        from django.shortcuts import redirect

        if request.method == "POST":
            logout(request)
            request.session["owner_console_notice"] = "signed_out"
        return redirect("admin:login")

    def get_urls(self):
        from apps.activity.views import activity_log
        from apps.subscriptions.finance import finance

        from .platform_settings import asset, workspace
        from .readiness import console
        from .review_desk import assistance, desk, media
        from .staff_directory import staff_action, staff_directory

        return [
            path("reviews/", self.admin_view(lambda request: desk(request, self)), name="review-desk"),
            path("reviews/<slug:kind>/<uuid:pk>/", self.admin_view(media), name="desk-media"),
            path("assistance/", self.admin_view(lambda request: assistance(request, self)), name="member-assistance"),
            path("readiness/", self.admin_view(lambda request: console(request, self)), name="production-readiness"),
            path("settings/", self.admin_view(lambda request: workspace(request, self)), name="platform-settings"),
            path("settings/assets/<slug:kind>/", self.admin_view(asset), name="settings-asset"),
            path("settings/<slug:section>/", self.admin_view(lambda request, section: workspace(request, self, section)), name="settings-section"),
            path("staff/", self.admin_view(lambda request: staff_directory(request, self)), name="staff-directory"),
            path("staff/<uuid:pk>/<slug:action>/", self.admin_view(
                lambda request, pk, action: staff_action(request, self, pk, action)
            ), name="staff-action"),
            path("activity/", self.admin_view(lambda request: activity_log(request, self)), name="activity-log"),
            path("finance/", self.admin_view(lambda request: finance(request, self)), name="finance"),
            path("billing/", self.admin_view(self.billing), name="billing"),
            path("invite/", self.admin_view(self.invite), name="invite-owner"),
            *super().get_urls(),
        ]

    def index(self, request, extra_context=None):
        from django.shortcuts import redirect

        from apps.subscriptions.owner_metrics import owner_overview

        from .console_roles import HOME
        from .staff_access import console_role

        if not request.user.is_superuser:
            return redirect(HOME[console_role(request.user)])

        return super().index(
            request, {"metrics": owner_overview(request.GET), **(extra_context or {})}
        )

    def each_context(self, request):
        from .platform_settings import brand_settings

        context = super().each_context(request)
        context["console_brand"] = brand_settings()
        context["site_header"] = context["console_brand"].get("brand_name") or self.site_header
        return context

    def billing(self, request):
        from apps.subscriptions.owner_billing import owner_billing

        request.current_app = self.name
        return owner_billing(request, self)

    def invite(self, request):
        from .staff_access import owner_invite

        request.current_app = self.name
        return owner_invite(request, self)

    def has_permission(self, request):
        from .console_auth import valid_proof
        from .staff_access import STAFF_SESSION, eligible_owner

        return eligible_owner(request.user) and valid_proof(request) and getattr(request, "session", {}).get(
            STAFF_SESSION
        ) == str(request.user.pk)


class OwnerAdminConfig(AdminConfig):
    default_site = "config.admin.OwnerAdminSite"
