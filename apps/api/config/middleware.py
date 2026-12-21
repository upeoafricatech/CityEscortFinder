import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.middleware import SessionMiddleware
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.csrf import csrf_failure as django_csrf_failure

from apps.accounts.roles import is_member_account

from .platform_settings import platform_name
from .staff_access import LEGACY_STAFF_SESSION, STAFF_SESSION, eligible_owner


def owner_console_request(request):
    return request.path_info.startswith("/admin/") or request.path_info == "/admin"


class WorkspaceSessionMiddleware(SessionMiddleware):
    """Run Django's session and CSRF machinery with the console cookie names on console routes."""

    @staticmethod
    def cookie_names():
        return (
            (settings.SESSION_COOKIE_NAME, settings.OWNER_SESSION_COOKIE_NAME),
            (settings.CSRF_COOKIE_NAME, settings.OWNER_CSRF_COOKIE_NAME),
        )

    def process_request(self, request):
        if owner_console_request(request):
            for member_name, owner_name in self.cookie_names():
                request.COOKIES.pop(member_name, None)
                if owner_name in request.COOKIES:
                    request.COOKIES[member_name] = request.COOKIES[owner_name]
        super().process_request(request)

    def process_response(self, request, response):
        response = super().process_response(request, response)
        if owner_console_request(request):
            for member_name, owner_name in self.cookie_names():
                cookie = response.cookies.pop(member_name, None)
                if cookie is not None:
                    response.cookies[owner_name] = cookie.value
                    response.cookies[owner_name].update(cookie)
                    response.cookies[owner_name]["path"] = "/admin/"
        return response


def member_session_boundary(get_response):
    def middleware(request):
        if (
            not owner_console_request(request)
            and request.user.is_authenticated
            and (
                STAFF_SESSION in request.session
                or LEGACY_STAFF_SESSION in request.session
                or not is_member_account(request.user)
            )
        ):
            # Old, shared owner sessions can point the browser to the dedicated sign-in.
            request.owner_sign_in_required = (
                eligible_owner(request.user)
                and str(request.user.pk) in (
                    request.session.get(STAFF_SESSION),
                    request.session.get(LEGACY_STAFF_SESSION),
                )
            )
            # Parallel member requests must not erase the legacy routing hint.
            if request.owner_sign_in_required:
                request.COOKIES.pop(settings.SESSION_COOKIE_NAME, None)
            request.session = request.session.__class__()
            request.user = request._cached_user = request._acached_user = AnonymousUser()
        response = get_response(request)
        if (
            request.path_info.startswith("/api/v1/")
            and request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and 200 <= response.status_code < 300
            and is_member_account(request.user)
        ):
            now = timezone.now()
            cutoff = now - timedelta(minutes=5)
            if not request.user.last_activity_at or request.user.last_activity_at < cutoff:
                get_user_model().objects.filter(pk=request.user.pk, is_active=True).filter(
                    Q(last_activity_at__isnull=True) | Q(last_activity_at__lt=cutoff)
                ).update(last_activity_at=now)
        return response

    return middleware


def api_response_headers(get_response):
    def middleware(request):
        response = get_response(request)
        if request.path.startswith(("/api/", "/health/")):
            response["Cache-Control"] = "private, no-store"
            if not response.has_header("X-Request-ID"):
                response["X-Request-ID"] = str(uuid.uuid4())
        return response

    return middleware


def csrf_failure(request, reason=""):
    if request.path.startswith("/api/"):
        return JsonResponse(
            {"detail": "Security token is invalid. Refresh and try again."}, status=403
        )
    if request.method == "POST" and request.path.rstrip("/") == "/admin/login":
        from django.core.exceptions import NON_FIELD_ERRORS
        from django.middleware.csrf import get_token
        from django.shortcuts import render

        from config.staff_access import OwnerAuthenticationForm, bootstrap_open

        get_token(request)
        form = OwnerAuthenticationForm(request)
        form._errors = {
            NON_FIELD_ERRORS: form.error_class(["Wrong email or password."])
        }
        return render(
            request,
            "admin/owner_login.html",
            {
                "form": form,
                "next": "",
                "site_header": platform_name(),
                "first_owner": bootstrap_open(request),
            },
        )
    return django_csrf_failure(request, reason)


def console_host(get_response):
    def middleware(request):
        if settings.PRODUCTION:
            from django.http import HttpResponseNotFound

            console = owner_console_request(request)
            on_console = request.get_host().partition(":")[0].lower() == settings.CONSOLE_HOST
            if console != on_console or (console and not settings.CONSOLE_ENABLED):
                return HttpResponseNotFound()
        response = get_response(request)
        if owner_console_request(request):
            response["Cache-Control"] = "private, no-store"
            response["X-Robots-Tag"] = "noindex, nofollow"
            response["Referrer-Policy"] = "no-referrer"
            response.setdefault("Content-Security-Policy", "frame-ancestors 'none'; base-uri 'self'; object-src 'none'")
            response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response
    return middleware
