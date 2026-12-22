"""Development-only projection of the local illustration, outside the public API."""

import os

from django.conf import settings
from django.db.models import Prefetch
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.profiles.models import ContentReport
from apps.profiles.scanning import cleared

from .models import AgencyPhoto, AgencyRosterMedia, MassageAgency

ART = "ea38e27a-26ca-4621-9c47-bc3472ac543b"


def enabled():
    return settings.DEBUG and os.environ.get("LOCAL_AGENCY_PREVIEW") == "bang-spot"


def local_entry(entry):
    return (enabled() and entry.agency_id == 1 and entry.preview_position is not None
            and entry.status == "review" and entry.agency.name == "Bang Spot")


def visible_agency():
    return get_object_or_404(
        MassageAgency.published(), pk=1, name="Bang Spot", gallery__pk__in=cleared(AgencyPhoto.objects.filter(pk=ART)),
        gallery__status="approved", gallery__illustrated=True, gallery__cover=True,
    )


@never_cache
@require_safe
def local_agency(request):
    if not enabled() or request.get_host().split(":")[0] != "api":
        raise Http404
    agency = visible_agency()
    entries = agency.roster.filter(preview_position__isnull=False, status="review").exclude(
        pk__in=ContentReport.held_ids("person_id"),
    ).order_by("preview_position")
    approved = cleared(AgencyRosterMedia.objects.all()).filter(status="approved", replaces=None).only("id", "kind", "entry_id")
    return JsonResponse([
        {"position": row.preview_position, "name": row.display_name, "gender": row.details.get("gender", ""),
         "media": [{"id": item.pk, "kind": item.kind} for item in row.visible_media]}
        for row in entries.prefetch_related(Prefetch("media", queryset=approved, to_attr="visible_media"))
    ], safe=False)


@never_cache
@require_safe
def preview_file(request, pk):
    from .roster_media import serve_media

    if not enabled() or request.get_host().split(":")[0] not in ("localhost", "127.0.0.1"):
        raise Http404
    item = get_object_or_404(
        cleared(AgencyRosterMedia.objects.all()).exclude(entry_id__in=ContentReport.held_ids("person_id")),
        pk=pk, entry__agency=visible_agency(), entry__status="review",
        entry__preview_position__isnull=False, status="approved", replaces=None,
    )
    return serve_media(request, item)
