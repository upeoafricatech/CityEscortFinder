from django.contrib.admin import AdminSite
from django.contrib.admin.apps import AdminConfig


class OwnerAdminSite(AdminSite):
    site_header = "CityEscortFinder owner console"
    site_title = "Owner console"
    index_title = "Directory management"

    def has_permission(self, request):
        return super().has_permission(request) and request.user.is_superuser


class OwnerAdminConfig(AdminConfig):
    default_site = "config.admin.OwnerAdminSite"
