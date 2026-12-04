from django.contrib import admin

from .models import Announcement


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "show_on_dashboards",
        "show_on_site",
        "published",
        "created_at",
    )
    list_filter = ("published", "show_on_dashboards", "show_on_site")
    search_fields = ("title", "message")
    fields = (
        "title",
        "message",
        "link",
        "link_label",
        "show_on_dashboards",
        "show_on_site",
        "published",
    )
