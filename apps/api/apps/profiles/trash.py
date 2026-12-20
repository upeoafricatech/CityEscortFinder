from datetime import timedelta

from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import ListingOnboarding, User
from apps.locations.models import AgencyCapacityRequest, MassageAgency
from apps.subscriptions.models import MembershipReceipt, Subscription

from .models import ContentReport, Profile, ProfilePhoto, ProfileVideo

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
    reports = ContentReport.objects.filter(profile=profile)
    for model, ids in (
        (ProfilePhoto, profile.photos.values_list("pk", flat=True)),
        (ProfileVideo, profile.videos.values_list("pk", flat=True)),
        (ContentReport, reports.values_list("pk", flat=True)),
        (Profile, [profile.pk]),
    ):
        remove_admin_history(model, ids)
    reports.delete()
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
    profile = Profile.objects.select_for_update().filter(owner=owner).first()
    if profile:
        purge_profile(profile)
    agencies = MassageAgency.objects.filter(owner=owner)
    terms = Subscription.objects.filter(owner=owner)
    terms_ids = terms.values_list("pk", flat=True)
    receipts = MembershipReceipt.objects.filter(subscription__owner=owner)
    remove_admin_history(MembershipReceipt, receipts.values_list("pk", flat=True))
    remove_admin_history(Subscription, terms_ids)
    remove_admin_history(MassageAgency, agencies.values_list("pk", flat=True))
    requests = AgencyCapacityRequest.objects.filter(Q(agency__owner=owner) | Q(draft__owner=owner))
    remove_admin_history(AgencyCapacityRequest, requests.values_list("pk", flat=True))
    requests.delete()
    AgencyCapacityRequest.objects.filter(term__in=terms).update(term=None)
    receipts.delete()
    terms.delete()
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
