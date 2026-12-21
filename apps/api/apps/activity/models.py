from django.db import models
from django.utils import timezone


class ActivityEvent(models.Model):
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    source = models.CharField(max_length=12)
    actor_key = models.CharField(max_length=32, blank=True, db_index=True)
    subject_key = models.CharField(max_length=32, blank=True, db_index=True)
    action = models.CharField(max_length=12)
    resource = models.CharField(max_length=100)
    record_key = models.CharField(max_length=128, blank=True, db_index=True)
    fields = models.TextField(blank=True)
    operation = models.CharField(max_length=128, blank=True)
    request_key = models.CharField(max_length=36, blank=True, db_index=True)
    http_status = models.PositiveSmallIntegerField(null=True)
    duration_ms = models.PositiveIntegerField(null=True)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["action", "-id"]), models.Index(fields=["source", "-id"])]
