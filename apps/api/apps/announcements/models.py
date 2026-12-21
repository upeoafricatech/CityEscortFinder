from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Announcement(models.Model):
    title = models.CharField(max_length=120)
    message = models.TextField(max_length=500)
    link = models.URLField(blank=True)
    link_label = models.CharField(max_length=40, blank=True)
    show_on_dashboards = models.BooleanField(
        default=True,
        help_text="Show in the notification menu on signed-in member dashboards.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        editable=False,
        on_delete=models.SET_NULL,
        related_name="announcements",
    )
    show_on_site = models.BooleanField(
        default=False,
        help_text="Show on the public site for every visitor.",
    )
    published = models.BooleanField(
        default=False,
        help_text="Publishing sends it to the places selected above.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def clean(self):
        if self.published and not (self.show_on_dashboards or self.show_on_site):
            raise ValidationError(
                "Choose dashboards, the public site, or both before publishing."
            )
        if self.link_label and not self.link:
            raise ValidationError(
                {"link": "Add a link, or leave the link label empty."}
            )
        if self.link and not self.link.startswith(("https://", "http://")):
            raise ValidationError({"link": "Enter an http or https link."})


class AnnouncementRead(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    announcement = models.ForeignKey(Announcement, on_delete=models.CASCADE)
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "announcement"], name="one_announcement_read_per_member"),
        ]


class ListingExpiryNotice(models.Model):
    profile = models.ForeignKey("profiles.Profile", on_delete=models.CASCADE)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["profile", "expires_at"], name="one_listing_notice_per_expiry"),
        ]


class ConsoleDevice(models.Model):
    session = models.ForeignKey("sessions.Session", on_delete=models.CASCADE, null=True, editable=False)
    """Dedicated console subscription, independent of member push settings."""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    endpoint = models.CharField(max_length=1500, unique=True)
