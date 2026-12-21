import json
from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic
from uuid import UUID, uuid4

from django.db import connection
from django.urls import Resolver404, resolve

from .models import ActivityEvent

_context = ContextVar("activity_context", default={})
DECISIONS = {
    "pause", "resume", "suspend", "reactivate", "review", "approve", "reject",
    "record-age", "record-identity", "publish", "record-payment", "unpublish",
    "clear-age", "clear-identity", "role", "reset-factor", "signout", "trash", "restore", "delete", "revoke",
}
PUBLIC_READS = {"schema", "pricing", "profile-list", "profile-detail", "profile-detail-by-slug",
                "featured-profiles", "listing-services", "public-videos", "public-video-file",
                "public-photo-file", "locations", "location-catalog", "massage-agencies",
                "featured-agencies", "massage-agency-detail", "announcements"}


def prepare_sqlite(sender, connection, **kwargs):
    if connection.vendor == "sqlite":
        connection.connection.create_function("activity_context", 1, lambda key: _context.get().get(key, ""))


@contextmanager
def audit_context(values):
    # PostgreSQL connections can serve several users over their lifetime.
    # Restore attribution even when a view fails. Discard a connection that cannot be reset.
    token = _context.set(values)
    try:
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('directory.activity', %s, false)", [json.dumps(values)])
        yield
    finally:
        previous = token.old_value
        _context.reset(token)
        if connection.vendor == "postgresql" and connection.connection is not None:
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT set_config('directory.activity', %s, false)",
                                   [json.dumps(previous) if isinstance(previous, dict) else ""])
            except Exception:
                connection.close()
                raise


def actor_values(user):
    if user.is_authenticated:
        return {"source": "staff" if user.is_staff else "member", "actor_key": user.pk.hex}
    return {"source": "visitor", "actor_key": ""}


def activity_middleware(get_response):
    def middleware(request):
        console = request.path_info.startswith("/admin/")
        if not (console or request.path_info.startswith("/api/v1/")):
            return get_response(request)
        try:
            match = resolve(request.path_info, getattr(request, "urlconf", None))
        except Resolver404:
            return get_response(request)
        name = match.view_name
        if not match.url_name or name in {"session", "owner-session", "admin:jsi18n"}:
            return get_response(request)
        read = request.method in {"GET", "HEAD", "OPTIONS"}
        # Exclude public browsing, polling and assets. Google callback can sign a user in on GET.
        if read and name != "google-callback" and not console and (
            not request.user.is_authenticated or name in PUBLIC_READS
        ):
            return get_response(request)
        if read and console and not request.user.is_authenticated:
            return get_response(request)
        decision = match.kwargs.get("decision")
        if name == "admin:staff-action":
            decision = match.kwargs.get("action")
        operation = f"{request.method} {name}"
        if decision in DECISIONS:
            operation += f" {decision}"
        values = {**actor_values(request.user), "operation": operation, "request_key": str(uuid4())}
        start = monotonic()
        with audit_context(values):
            response = get_response(request)
            actor = actor_values(request.user) if request.user.is_authenticated else {
                "source": values["source"], "actor_key": values["actor_key"],
            }
            denied = response.status_code >= 400 or (
                name == "admin:login" and request.method == "POST" and not request.user.is_authenticated
            )
            target = match.kwargs.get("pk", match.kwargs.get("object_id", ""))
            if not isinstance(target, (int, UUID)):
                try:
                    target = str(UUID(target)) if target else ""
                except ValueError:
                    target = target if target.isascii() and target.isdigit() and len(target) <= 18 else ""
            ActivityEvent.objects.create(
                **actor, request_key=values["request_key"], operation=operation,
                action="failed" if denied else ("view" if read else "request"),
                resource=name, record_key=str(target), http_status=response.status_code,
                duration_ms=round((monotonic() - start) * 1000),
            )
        response["X-Request-ID"] = values["request_key"]
        return response
    return middleware
