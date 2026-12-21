"""Only the local Next server may read these fictional test listings."""
from datetime import timedelta

from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .models import Profile, ProfilePhoto, ProfileVideo, local_cards_enabled
from .photos import serve_photo
from .videos import serve_video


@never_cache
@require_safe
def local_cards(request, key=None, ext=None):
    if not local_cards_enabled() or request.get_host().split(":")[0] != "api":
        raise Http404
    eligible = Profile.objects.published(include_samples=True).with_directory_tier().with_public_card()
    samples = eligible.filter(local_sample__isnull=False)
    if key:
        person = get_object_or_404(samples, local_sample=key)
        if ext == "webp":
            return serve_photo(request, get_object_or_404(
                ProfilePhoto, profile=person, pk=person.card_photo_id, status="approved"
            ))
        if ext == "mp4":
            video = ProfileVideo.objects.filter(profile=person, status="approved").order_by("-pk").first()
            if video:
                return serve_video(request, video)
        raise Http404

    rows = list(samples.select_related("city", "area"))
    covers = {}
    for city, sample in eligible.filter(
        city_id__in={p.city_id for p in rows}, card_photo_id__isnull=False
    ).order_by("-badge_tier", "-created_at", "pk").values_list("city_id", "local_sample"):
        covers.setdefault(city, sample)
    return JsonResponse([{
        "id": p.local_sample, "display_name": p.display_name, "town": p.city.name,
        "areaName": p.area.name if p.area else "", "age": p.public_age, "gender": p.gender,
        "has_video": p.has_video, "directory_tier": p.directory_tier,
        "city_cover": covers.get(p.city_id) == p.local_sample,
        "contact_phone": p.contact_phone if p.contact_phone.startswith("+254000") else "",
        "is_new": p.created_at >= timezone.now() - timedelta(days=7),
    } for p in rows], safe=False)
