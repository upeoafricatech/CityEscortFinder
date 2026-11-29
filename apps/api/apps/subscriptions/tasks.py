from celery import shared_task
from django.utils import timezone

from .models import Subscription


@shared_task
def expire_memberships():
    now = timezone.now()
    Subscription.objects.filter(
        status=Subscription.Status.ACTIVE,
        ends_at__lte=now,
    ).update(status=Subscription.Status.EXPIRED, updated_at=now)
