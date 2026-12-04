from django.core.exceptions import ValidationError
from django.db import models


class Announcement(models.Model):
    title = models.CharField(max_length=120)
    message = models.TextField(max_length=500)
    link = models.URLField(blank=True)
    link_label = models.CharField(max_length=40, blank=True)
    show_on_dashboards = models.BooleanField(
        default=True,
        help_text="Show at the top of every signed-in member dashboard.",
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
