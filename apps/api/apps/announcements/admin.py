from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.views.decorators.http import require_POST

from .models import Announcement


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = (
            "title",
            "message",
            "link",
            "link_label",
            "show_on_dashboards",
            "show_on_site",
            "published",
        )
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Short heading"}),
            "message": forms.Textarea(
                attrs={"rows": 7, "placeholder": "What people should know"}
            ),
            "link": forms.URLInput(attrs={"placeholder": "https://"}),
            "link_label": forms.TextInput(attrs={"placeholder": "Register"}),
        }
        labels = {
            "link_label": "Link label",
            "show_on_dashboards": "Member dashboards",
            "show_on_site": "Public site",
            "published": "Published",
        }
        help_texts = {
            "message": "Up to 500 characters.",
            "link": "Optional. Use an http or https address.",
            "link_label": "Text on the link. Leave this blank for a plain link.",
            "show_on_dashboards": "Notification menu for signed-in members.",
            "show_on_site": "Banner above the public header.",
            "published": "Sends it to the places selected here.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.fields["published"].initial = True


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    form = AnnouncementForm
    change_list_template = "admin/announcement_change_list.html"
    change_form_template = "admin/announcement_change_form.html"
    search_fields = ("title", "message")
    list_display = ("title", "message", "show_on_dashboards", "created_at")
    column_labels = {"show_on_dashboards": "Shown on", "created_at": "Added · EAT"}
    list_filter = ("show_on_dashboards", "show_on_site", "published", "created_at")
    actions = None
    fields = (
        "title",
        "message",
        "link",
        "link_label",
        "show_on_dashboards",
        "show_on_site",
        "published",
    )

    def get_urls(self):
        return [
            path(
                "<int:pk>/publish/",
                self.admin_site.admin_view(require_POST(self.set_published)),
                name="announcement-publish",
            ),
            *super().get_urls(),
        ]

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        extra_context = {
            "title": "New announcement" if object_id is None else "Edit announcement",
            **(extra_context or {}),
        }
        return super().changeform_view(request, object_id, form_url, extra_context)

    def changelist_view(self, request, extra_context=None):
        extra_context = {"title": "Announcements", **(extra_context or {})}
        response = super().changelist_view(request, extra_context)
        if not hasattr(response, "context_data"):
            return response
        response.context_data["announcements"] = response.context_data["cl"].result_list
        response.context_data["latest_id"] = (
            self.get_queryset(request)
            .order_by("-created_at", "-pk")
            .values_list("pk", flat=True)
            .first()
        )
        return response

    def set_published(self, request, pk):
        announcement = get_object_or_404(self.get_queryset(request), pk=pk)
        if not self.has_change_permission(request, announcement):
            raise PermissionDenied
        publish = request.POST.get("published") == "1"
        announcement.published = publish
        if publish:
            try:
                announcement.full_clean()
            except ValidationError as error:
                self.message_user(request, "; ".join(error.messages), messages.ERROR)
                return HttpResponseRedirect(
                    reverse(
                        "admin:announcements_announcement_change",
                        args=[announcement.pk],
                    )
                )
        announcement.save()
        self.log_change(
            request, announcement, "Published" if publish else "Unpublished"
        )
        self.message_user(
            request,
            "Announcement published." if publish else "Announcement unpublished.",
        )
        return HttpResponseRedirect(
            reverse("admin:announcements_announcement_changelist")
        )

    def save_model(self, request, obj, form, change):
        if obj.created_by_id is None:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
