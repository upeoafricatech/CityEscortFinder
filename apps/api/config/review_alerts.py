import json
from pathlib import Path

from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST, require_safe

from apps.announcements.models import ConsoleDevice
from apps.announcements.tasks import outstanding
from apps.subscriptions.push import DeviceSerializer, delivery_key, public_key


def summary():
    rows = outstanding().order_by("-updated_at", "pk")
    return {
        "count": rows.count(),
        "items": [
            {
                "name": name or "Untitled profile",
                "url": reverse("admin:profiles_profile_change", args=[pk]),
                "label": "Returned to draft" if status == "draft" else "Edits awaiting review",
            }
            for pk, name, status in rows.values_list("pk", "display_name", "moderation_status")[:6]
        ],
    }


@require_safe
def alerts(request):
    return JsonResponse(summary())


@require_POST
def device(request):
    try:
        body = json.loads(request.body)
    except (ValueError, UnicodeError):
        return JsonResponse({"error": "Invalid request"}, status=400)
    data = DeviceSerializer(data=body)
    if not data.is_valid():
        return JsonResponse({"error": "Unsupported subscription"}, status=400)
    endpoint = data.validated_data["endpoint"]
    session = request.session.session_key
    if data.validated_data["check"]:
        return JsonResponse({"enabled": bool(session and ConsoleDevice.objects.filter(
            owner=request.user, session_id=session, endpoint=endpoint, session__expire_date__gt=timezone.now(),
        ).exists())})
    if data.validated_data["enabled"]:
        from apps.subscriptions.models import PushDevice
        if PushDevice.objects.filter(endpoint=endpoint).exists():
            return HttpResponse(status=409)
        if not session:
            return HttpResponse(status=403)
        if not delivery_key():
            return JsonResponse({"error": "Push unavailable"}, status=503)
        if ConsoleDevice.objects.filter(owner=request.user, session__expire_date__gt=timezone.now()).exclude(endpoint=endpoint).count() >= 10:
            return JsonResponse({"error": "Device limit reached"}, status=400)
        ConsoleDevice.objects.update_or_create(endpoint=endpoint, defaults={"owner": request.user, "session_id": session})
    else:
        ConsoleDevice.objects.filter(owner=request.user, endpoint=endpoint, session_id=session).delete()
    return HttpResponse(status=204)


@require_safe
def manifest(request):
    return JsonResponse({
        "id": "/admin/", "start_url": "/admin/", "scope": "/admin/",
        "name": "Directory Admin", "short_name": "Admin", "display": "standalone",
        "theme_color": "#74328B", "background_color": "#ffffff",
        "icons": [{"src": f"/icon-{size}.png", "sizes": f"{size}x{size}", "type": "image/png"}
                  for size in (192, 512)],
    }, content_type="application/manifest+json")


@require_safe
def worker(request):
    source = Path(__file__).parent / "static" / "owner" / "review-worker.js"
    return HttpResponse(source.read_bytes(), content_type="application/javascript", headers={"Cache-Control": "no-store"})


def push_key():
    key = delivery_key()
    return public_key(key) if key else ""
