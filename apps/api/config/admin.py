from django.conf import settings
from django.contrib.admin import AdminSite
from django.contrib.admin.apps import AdminConfig
from django.urls import path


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

        response = super().login(
            request, {"first_owner": bootstrap_open(request), **(extra_context or {})}
        )
        if (
            request.method == "POST"
            and response.status_code == 302
            and eligible_owner(request.user)
        ):
            request.session[STAFF_SESSION] = str(request.user.pk)
        return response

    def get_urls(self):
        return [
            path("invite/", self.admin_view(self.invite), name="invite-owner"),
            *super().get_urls(),
        ]

    def index(self, request, extra_context=None):
        from apps.subscriptions.owner_metrics import owner_overview

        return super().index(
            request, {"metrics": owner_overview(request.GET), **(extra_context or {})}
        )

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
