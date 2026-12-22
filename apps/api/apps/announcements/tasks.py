from functools import partial

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.profiles.models import Profile
from apps.subscriptions.push import delivery_key, notify
from config.staff_access import eligible_owner

from .models import ConsoleDevice


def outstanding():
    return Profile.objects.available().filter(
        Q(moderation_status="approved", listing_edit__status="pending")
        | Q(moderation_status="draft", listing_edit__status="draft")
    )


def queue_edit_alert(pk, version):
    if settings.WEB_PUSH_PRIVATE_KEY and settings.WEB_PUSH_CONTACT:
        transaction.on_commit(partial(send_edit_alert.delay, str(pk), version), robust=True)


@shared_task
def send_edit_alert(pk, version):
    key = delivery_key()
    if not key or not outstanding().filter(pk=pk, listing_edit__version=version).exists():
        return
    deliver_alert(f"staff-edit:{pk}:{version}")


def queue_report_alert(pk):
    if settings.WEB_PUSH_PRIVATE_KEY and settings.WEB_PUSH_CONTACT:
        transaction.on_commit(partial(send_report_alert.delay, pk), robust=True)


@shared_task
def send_report_alert(pk):
    from apps.profiles.models import ContentReport

    report = ContentReport.objects.filter(pk=pk).first()
    if report and report.needs_priority:
        deliver_alert(f"staff-report:{pk}")


def deliver_alert(tag):
    key = delivery_key()
    if not key:
        return
    for device in ConsoleDevice.objects.filter(session__expire_date__gt=timezone.now()).select_related("owner").iterator():
        if device.owner.is_superuser and eligible_owner(device.owner):
            if cache.add(f"{tag}:{device.pk}", 1, timeout=86400):
                notify(device, key)
