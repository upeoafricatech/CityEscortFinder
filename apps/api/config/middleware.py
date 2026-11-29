import uuid

from django.http import JsonResponse
from django.views.csrf import csrf_failure as django_csrf_failure


def api_response_headers(get_response):
    def middleware(request):
        response = get_response(request)
        if request.path.startswith(("/api/", "/health/")):
            response["Cache-Control"] = "private, no-store"
            response["X-Request-ID"] = str(uuid.uuid4())
        return response

    return middleware


def csrf_failure(request, reason=""):
    if request.path.startswith("/api/"):
        return JsonResponse(
            {"detail": "Security token is invalid. Refresh and try again."}, status=403
        )
    return django_csrf_failure(request, reason)
