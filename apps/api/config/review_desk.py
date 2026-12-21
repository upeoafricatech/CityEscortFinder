"""Restricted operational views. Never accept identity documents in the console."""

from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from apps.accounts.models import User
from apps.accounts.roles import STAFF_IDENTITIES
from apps.activity.models import ActivityEvent
from apps.locations.agency_workflows import agency_phone
from apps.locations.models import (
    AgencyPhoto,
    AgencyRosterEntry,
    AgencyRosterMedia,
    RosterVerification,
)
from apps.locations.roster_media import accept_replacement, serve_media
from apps.profiles.models import Profile, ProfilePhoto, ProfileVideo
from apps.profiles.photos import serve_photo
from apps.profiles.videos import serve_video

from .staff_access import console_role

MEDIA = {"photos": ProfilePhoto, "videos": ProfileVideo, "gallery": AgencyPhoto, "roster-files": AgencyRosterMedia}
LABELS = {"checks": "Individual checks", "roster": "Agency checks", "listings": "Listing review",
          "photos": "Photos", "videos": "Videos", "gallery": "Agency gallery", "roster-files": "Roster media"}


def queues(user):
    role = console_role(user)
    permitted = []
    if role in {"admin", "verifier"}:
        permitted += ["checks", "roster"]
    if role in {"admin", "moderator"}:
        permitted += ["listings", *MEDIA]
    return {key: LABELS[key] for key in permitted}


def records(kind):
    if kind == "roster":
        return AgencyRosterEntry.objects.filter(profile=None, preview_position=None, status__in=["review", "active"])
    if kind in MEDIA:
        items = MEDIA[kind].objects.defer("data")
        if kind == "roster-files":
            return items.filter(entry__preview_position=None, entry__profile=None).exclude(entry__status="removed")
        if kind == "gallery":
            return items.filter(illustrated=False)
        return items.filter(profile__local_sample=None, profile__trashed_at=None)
    return Profile.objects.available().filter(local_sample=None)


@require_GET
def media(request, kind, pk):
    if kind not in MEDIA or kind not in queues(request.user):
        raise PermissionDenied
    item = get_object_or_404(records(kind), pk=pk)
    serve = {"roster-files": serve_media, "videos": serve_video}.get(kind, serve_photo)
    return serve(request, item)


def verification(item, action, now):
    if action not in {"age", "identity", "revoke-age", "revoke-identity", "withdraw"}:
        raise PermissionDenied
    if action == "withdraw":
        item.publication_consent = False
    elif action.endswith("age"):
        item.age_verified_at = now if action == "age" else None
        if not item.age_verified_at:
            item.verified_birth_date = None
    else:
        item.identity_verified_at = now if action == "identity" else None
    item.save()


def roster_check(item, action, data, now):
    if action == "verify":
        if not item.permission_at or not all(data.get(field) == "on" for field in ("adult", "identity", "consent")):
            raise PermissionDenied
        if item.contact_source == "agency" and item.contact_phone != agency_phone(item.agency):
            raise PermissionDenied
        item.age_verified = item.identity_verified = item.consent_verified = True
        # Reverification is independent of the content approval.
    elif action == "withdraw":
        item.age_verified = item.identity_verified = item.consent_verified = False
        item.status = "removed"
    elif action == "revoke":
        item.age_verified = item.identity_verified = item.consent_verified = False
        item.status = "review"
    else:
        raise PermissionDenied
    item.revision += 1
    item.save()
    if action == "verify":
        RosterVerification.objects.update_or_create(entry=item, defaults={"revision": item.revision, "checked_at": now})


def version(item, kind):
    if kind in MEDIA:
        return item.status
    return str(item.revision) if kind == "roster" else item.updated_at.isoformat()


@transaction.atomic
def decide(request, kind):
    data = request.POST
    action = data.get("decision", "")
    try:
        pk = int(data["item"]) if kind == "roster" else UUID(data["item"])
    except (ValueError, KeyError):
        raise Http404 from None
    item = get_object_or_404(records(kind).select_for_update(), pk=pk)
    if data.get("version") != version(item, kind):
        return HttpResponse("This record changed. Reload before reviewing.", status=409)
    reference = ""
    if kind in MEDIA and action == "retry":
        from apps.profiles.scanning import scan_one
        if item.status != "pending" or not settings.MEDIA_SCAN_REQUIRED:
            raise PermissionDenied
        result = scan_one(type(item), pk)
        ActivityEvent.objects.create(
            source="staff", actor_key=request.user.pk.hex, action="request", resource="review." + kind,
            record_key=str(item.pk), operation="scan " + result,
        )
        messages.info(request, "Scan passed. Review the file." if result == "clean" else "File remains quarantined.")
        return redirect(request.get_full_path())
    if kind in {"checks", "roster"}:
        try:
            reference = UUID(data.get("case", "")).hex
        except ValueError:
            return HttpResponse("Enter the external verification case UUID.", status=400)
        now = timezone.now()
        if kind == "checks":
            verification(item, action, now)
        else:
            roster_check(item, action, data, now)
    elif kind == "listings":
        if action == "hold":
            if item.moderation_status == "restricted":
                raise PermissionDenied
            item.suspended_from_status = item.moderation_status
            item.suspended_from_paused = item.paused
            item.moderation_status = "restricted"
            item.paused = True
        elif action in {"approved", "rejected"} and item.moderation_status == "pending":
            item.moderation_status = action
        else:
            raise PermissionDenied
        item.save()
    else:
        if action not in {"approved", "rejected"} or item.status != "pending":
            raise PermissionDenied
        if action == "approved":
            from apps.profiles.private_media import read_media

            read_media(item)
        if kind == "roster-files" and action == "approved":
            entry = item.entry
            from apps.locations.agencies import current_checks

            if not (entry.permission_at and entry.age_verified and entry.identity_verified
                    and entry.consent_verified and current_checks(entry)):
                raise PermissionDenied
            if item.replaces_id:
                accept_replacement(item)
        item.status = action
        item.save(update_fields=["status"])
    ActivityEvent.objects.create(
        source="staff", actor_key=request.user.pk.hex, action="request", resource="review." + kind,
        record_key=str(item.pk), operation=f"{action} {reference}".strip(),
    )
    messages.success(request, "Review saved.")
    return redirect(request.get_full_path())


@require_http_methods(["GET", "POST"])
def desk(request, site):
    tabs = queues(request.user)
    kind = request.GET.get("queue", next(iter(tabs), ""))
    if kind not in tabs:
        raise PermissionDenied
    if request.method == "POST":
        return decide(request, kind)
    items = records(kind)
    query = request.GET.get("q", "").strip()[:80]
    all_rows = request.GET.get("all") == "1"
    cutoff = timezone.now() - timedelta(days=settings.VERIFICATION_VALID_DAYS)
    if kind in MEDIA:
        from apps.profiles.models import MediaScan
        from apps.profiles.scanning import cleared
        items = items.annotate(scan_ready=Exists(cleared(MEDIA[kind].objects.filter(pk=OuterRef("pk")))))
        items = items.annotate(scan_state=MediaScan.objects.filter(
            object_id=OuterRef("pk"), model_name=MEDIA[kind]._meta.model_name,
        ).values("state")[:1])
        relation = {"gallery": "agency", "roster-files": "entry"}.get(kind, "profile")
        field = relation + ("__name" if relation == "agency" else "__display_name")
        items = items.select_related(relation).filter(status="pending")
    else:
        field = "display_name"
        if kind == "roster":
            items = items.select_related("agency", "verification")
            if not all_rows:
                items = items.filter(Q(status="review") | Q(verification=None) | Q(verification__checked_at__lte=cutoff))
        elif kind == "listings" and not all_rows:
            items = items.filter(Q(moderation_status="pending") | Q(listing_edit__status="pending"))
        elif kind == "checks" and not all_rows:
            now = timezone.now()
            items = items.exclude(age_verified_at__gt=cutoff, age_verified_at__lte=now,
                                  identity_verified_at__gt=cutoff, identity_verified_at__lte=now)
    if kind == "listings":
        items = items.select_related("city").prefetch_related("services")
    if query:
        items = items.filter(**{field + "__icontains": query})
    page = Paginator(items.order_by("pk"), 20).get_page(request.GET.get("page"))
    for item in page:
        item.snapshot = version(item, kind)
        if kind in MEDIA:
            item.heading = getattr(getattr(item, relation), field.split("__")[1])
            item.video = kind == "videos" or getattr(item, "kind", "") == "video"
        else:
            item.heading = item.display_name
    return render(request, "admin/review_desk.html", {
        **site.each_context(request), "title": "Review desk", "tabs": tabs, "kind": kind, "query": query,
        "rows": page, "all_rows": all_rows, "is_media": kind in MEDIA, "days": settings.VERIFICATION_VALID_DAYS,
    })


@require_http_methods(["GET", "POST"])
def assistance(request, site):
    if console_role(request.user) not in {"admin", "support"}:
        raise PermissionDenied
    member = None
    if request.method == "POST":
        member = User.objects.exclude(STAFF_IDENTITIES).filter(
            email__iexact=request.POST.get("email", "").strip(), trashed_at=None,
        ).values("is_active", "email_verified_at", "last_activity_at").first()
    return render(request, "admin/assistance.html", {
        **site.each_context(request), "title": "Account help", "member": member,
    })
