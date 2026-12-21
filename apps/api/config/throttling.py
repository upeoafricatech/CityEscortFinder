import hashlib
import time

from django.conf import settings
from django.core.cache import cache
from rest_framework.exceptions import APIException, Throttled
from rest_framework.throttling import BaseThrottle, ScopedRateThrottle


class IpScopedRateThrottle(ScopedRateThrottle):
    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


class UploadLimitUnavailable(APIException):
    status_code = 503
    default_detail = "Upload limits are temporarily unavailable. Please try again later."


class MediaUploadThrottle(BaseThrottle):
    """Atomic fixed windows shared across workers. Never store raw IPs in cache keys."""

    def allow_request(self, request, view):
        if request.method != "POST":
            return True
        kind = view.upload_kind
        if kind == "roster":
            kind = {"photos": "photo", "videos": "video"}.get(view.kwargs.get("collection"))
            if not kind:
                return True  # The view rejects unknown collections before processing.
        account_limit, network_limit = settings.UPLOAD_LIMITS[kind]
        now = int(time.time())
        window, elapsed = divmod(now, 3600)
        wait = 3600 - elapsed
        ident = self.get_ident(request) if settings.PRODUCTION else request.META.get("REMOTE_ADDR")
        address = hashlib.sha256((ident or "unknown").encode()).hexdigest()
        for scope, key, limit in (("account", request.user.pk, account_limit), ("network", address, network_limit)):
            bucket = f"uploads:{kind}:{window}:{scope}:{key}"
            try:
                cache.add(bucket, 0, timeout=wait + 2)
                count = cache.incr(bucket)
            except Exception as exc:
                raise UploadLimitUnavailable() from exc
            if count > limit:
                minutes = (wait + 59) // 60
                detail = f"Hourly {kind} limit reached for this {scope}. Try again in about {minutes} min."
                error = Throttled(detail=detail)
                error.wait = wait
                raise error
        return True
