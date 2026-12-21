from functools import partial

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.db.models import Q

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
    for device in ConsoleDevice.objects.select_related("owner").iterator():
        if eligible_owner(device.owner):
            notify(device, key)
