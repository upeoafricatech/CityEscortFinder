from uuid import uuid4

from celery import shared_task
from django.core.cache import cache
from django.utils import timezone

from apps.profiles.scanning import version

from .management.commands.check_release import media
from .readiness import MEDIA, PENDING


def queue_verification():
    token = uuid4().hex
    if not cache.add(PENDING, token, timeout=3600):
        return False
    try:
        cache.delete(MEDIA)
        verify_media.apply_async(args=[token], retry=False, expires=3600)
    except Exception:
        cache.delete(PENDING)
        raise
    return True


@shared_task
def verify_media(token):
    if cache.get(PENDING) != token:
        return
    result = {"at": timezone.now()}
    try:
        result["storage"] = media("check_private_media")
    except Exception:
        result["storage"] = ["storage-check-unavailable"]
    try:
        result["scanning"] = media("scan_private_media")
        result["signature"] = version()[1]
    except Exception:
        result["scanning"] = ["scanning-check-unavailable"]
    if cache.get(PENDING) == token:
        cache.set(MEDIA, result, timeout=3600)
        cache.delete(PENDING)
