from datetime import timedelta

from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import ListingOnboarding, User
from apps.locations.models import AgencyCapacityRequest, MassageAgency
from apps.subscriptions.models import (
    DarajaSandboxPayment,
    MembershipReceipt,
    OfflinePaymentSubmission,
    Subscription,
)
from apps.subscriptions.receipt_image import with_method

from .models import Profile, ProfilePhoto, ProfileVideo

RETENTION = timedelta(days=30)


def move_profile_to_trash(profile):
    if profile.trashed_at is None:
        profile.trashed_at = timezone.now()
        profile.paused = True
        profile.save(update_fields=["trashed_at", "paused", "updated_at"])


def remove_admin_history(model, identifiers):
    LogEntry.objects.filter(
        content_type=ContentType.objects.get_for_model(model),
        object_id__in=[str(identifier) for identifier in identifiers],
    ).delete()


def purge_profile(profile):
    for model, ids in (
        (ProfilePhoto, profile.photos.values_list("pk", flat=True)),
        (ProfileVideo, profile.videos.values_list("pk", flat=True)),
        (Profile, [profile.pk]),
    ):
        remove_admin_history(model, ids)
    ListingOnboarding.objects.filter(
        owner_id=profile.owner_id, kind=ListingOnboarding.Kind.INDIVIDUAL,
    ).delete()
    profile.delete()


@transaction.atomic
def purge_account(owner_id, cutoff):
    owner = User.objects.select_for_update().filter(
        pk=owner_id, trashed_at__lte=cutoff, is_staff=False, is_superuser=False,
        console_access_granted=False,
    ).first()
    if owner is None:
        return
    # Do not orphan a disputed debit or a reference awaiting reconciliation.
    if DarajaSandboxPayment.objects.filter(
        owner=owner, status__in=["starting", "pending", "review"],
    ).exists() or OfflinePaymentSubmission.with_receipt_status().filter(
        owner=owner, confirmed=False, rejected_at__isnull=True,
    ).exists():
        return
    terms = Subscription.objects.filter(owner=owner)
    requests = AgencyCapacityRequest.objects.filter(Q(agency__owner=owner) | Q(draft__owner=owner))
    settled = Q(status="paid", term__in=terms, payment_reference__isnull=False, paid_at__isnull=False)
    unpaid = Q(payment_reference__isnull=True, paid_at__isnull=True) & ~Q(status="paid")
    if requests.exclude(settled | unpaid).exists():
        return
    profile = Profile.objects.select_for_update().filter(owner=owner).first()
    if profile:
        purge_profile(profile)
    agencies = MassageAgency.objects.filter(owner=owner)
    # Resolve legacy payment methods before the source submissions are removed.
    receipts = MembershipReceipt.objects.filter(subscription__owner=owner, recorded_method__isnull=True)
    for receipt in with_method(receipts):
        MembershipReceipt.objects.filter(pk=receipt.pk).update(recorded_method=receipt.payment_method)
    remove_admin_history(MassageAgency, agencies.values_list("pk", flat=True))
    # Extra roster places have their own unique settlement reference.
    requests.filter(settled).update(agency=None, draft=None)
    remove_admin_history(AgencyCapacityRequest, requests.filter(unpaid).values_list("pk", flat=True))
    requests.filter(unpaid).delete()
    terms.filter(status__in=["pending", "active", "suspended"]).update(status=Subscription.Status.CANCELLED)
    terms.update(owner=None)
    agencies.delete()
    remove_admin_history(User, [owner.pk])
    owner.delete()


@transaction.atomic
def purge_listing(owner_id, cutoff):
    owner = User.objects.select_for_update().filter(pk=owner_id).first()
    if owner is None:
        return
    profile = Profile.objects.select_for_update().filter(owner=owner, trashed_at__lte=cutoff).first()
    if profile:
        purge_profile(profile)
