from celery import shared_task
from django.utils import timezone

from apps.accounts.models import User

from .models import Profile
from .trash import RETENTION, purge_account, purge_listing


@shared_task
def purge_expired_trash():
    cutoff = timezone.now() - RETENTION
    for owner_id in User.objects.filter(trashed_at__lte=cutoff).values_list("pk", flat=True).iterator():
        purge_account(owner_id, cutoff)
    for owner_id in Profile.objects.filter(trashed_at__lte=cutoff).values_list("owner_id", flat=True).iterator():
        purge_listing(owner_id, cutoff)

@shared_task
def scan_media():
    from django.conf import settings

    from .scanning import retry_batch

    if settings.MEDIA_SCAN_REQUIRED:
        retry_batch()
