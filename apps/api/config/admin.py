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
        return [
            path("billing/", self.admin_view(self.billing), name="billing"),
            path("invite/", self.admin_view(self.invite), name="invite-owner"),
            *super().get_urls(),
        ]

    def index(self, request, extra_context=None):
        from apps.subscriptions.owner_metrics import owner_overview

        return super().index(
            request, {"metrics": owner_overview(request.GET), **(extra_context or {})}
        )

    def billing(self, request):
        from apps.subscriptions.owner_billing import owner_billing

        request.current_app = self.name
        return owner_billing(request, self)

    def invite(self, request):
        from .staff_access import owner_invite

        request.current_app = self.name
        return owner_invite(request, self)

    def has_permission(self, request):
        from .staff_access import STAFF_SESSION, eligible_owner

        return eligible_owner(request.user) and getattr(request, "session", {}).get(
            STAFF_SESSION
        ) == str(request.user.pk)


class OwnerAdminConfig(AdminConfig):
    default_site = "config.admin.OwnerAdminSite"
