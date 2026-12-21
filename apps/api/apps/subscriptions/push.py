import base64
import re
import time
from datetime import timedelta
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

import jwt
from celery import shared_task
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .daraja import NoRedirect
from .models import PaymentNotice, PushDevice
from .reminders import unpaid

ENDPOINT = re.compile(
    r"https://(?:fcm\.googleapis\.com/(?:fcm/send|wp)/|updates\.push\.services\.mozilla\.com/wpush/v[12]/"
    r"|web\.push\.apple\.com/)[A-Za-z0-9_:.~%=-]{8,1400}"
)


def delivery_key():
    if not settings.WEB_PUSH_PRIVATE_KEY or not re.fullmatch(r"mailto:[^\s@]+@[^\s@]+", settings.WEB_PUSH_CONTACT):
        return None
    try:
        key = serialization.load_pem_private_key(settings.WEB_PUSH_PRIVATE_KEY.encode(), password=None)
    except (ValueError, TypeError, UnsupportedAlgorithm):
        return None
    if isinstance(key, ec.EllipticCurvePrivateKey) and isinstance(key.curve, ec.SECP256R1):
        return key


def public_key(key):
    raw = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


class DeviceSerializer(serializers.Serializer):
    endpoint = serializers.RegexField(ENDPOINT, max_length=1500)
    enabled = serializers.BooleanField()
    check = serializers.BooleanField(default=False)

    def validate_endpoint(self, value):
        if not ENDPOINT.fullmatch(value):
            raise serializers.ValidationError("Unsupported push service.")
        return value


class PushConfig(serializers.Serializer):
    key = serializers.CharField()


class Devices(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = DeviceSerializer

    @extend_schema(responses=PushConfig)
    def get(self, request):
        key = delivery_key()
        return Response({"key": public_key(key) if key else ""})

    @extend_schema(responses={204: None})
    def post(self, request):
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        endpoint = data.validated_data["endpoint"]
        session = request.session.session_key
        if data.validated_data["check"]:
            return Response({"enabled": bool(session and PushDevice.objects.filter(
                owner=request.user, session_id=session, endpoint=endpoint, session__expire_date__gt=timezone.now(),
            ).exists())})
        if data.validated_data["enabled"]:
            from apps.announcements.models import ConsoleDevice
            if ConsoleDevice.objects.filter(endpoint=endpoint).exists():
                return Response(status=409)
            if not session:
                return Response(status=403)
            if not delivery_key():
                return Response({"detail": "Push is unavailable."}, status=400)
            if PushDevice.objects.filter(owner=request.user, session__expire_date__gt=timezone.now()).exclude(endpoint=endpoint).count() >= 10:
                return Response({"detail": "Device limit reached."}, status=400)
            PushDevice.objects.update_or_create(endpoint=endpoint, defaults={"owner": request.user, "session_id": session})
        else:
            PushDevice.objects.filter(owner=request.user, endpoint=endpoint, session_id=session).delete()
        return Response(status=204)


def notify(device, key):
    if not ENDPOINT.fullmatch(device.endpoint):
        return False
    # Empty payload keeps payment and directory data off the lock screen.
    token = jwt.encode({"aud": "https://" + urlsplit(device.endpoint).netloc,
                        "sub": settings.WEB_PUSH_CONTACT, "exp": int(time.time()) + 300}, key, algorithm="ES256")
    request = Request(device.endpoint, data=b"", headers={
        "TTL": "300", "Authorization": f"vapid t={token}, k={public_key(key)}",
    })
    try:
        with build_opener(NoRedirect()).open(request, timeout=5) as result:
            return result.status in (200, 201, 202, 204)
    except HTTPError as error:
        if error.code in (404, 410):
            type(device).objects.filter(pk=device.pk, owner_id=device.owner_id, endpoint=device.endpoint).delete()
    except OSError:
        pass
    return False


@shared_task
def dispatch():
    key = delivery_key()
    if not key:
        return
    pending = PaymentNotice.objects.filter(push_status="queued")
    pending.filter(created_at__lt=timezone.now() - timedelta(hours=1)).update(push_status="expired")
    for notice in pending.order_by("pk")[:25]:
        if not pending.filter(pk=notice.pk).update(push_status="sending"):
            continue
        status = "skipped"
        eligible = not notice.event.startswith("reminder-") or (
            notice.reminder_rate_id and unpaid().filter(
                owner_id=notice.owner_id, rate_id=notice.reminder_rate_id,
            ).exists()
        )
        if eligible and not notice.read_at:
            devices = PushDevice.objects.filter(
                owner_id=notice.owner_id, owner__is_active=True, session__expire_date__gt=timezone.now(),
                updated_at__lte=notice.created_at,
            )
            if devices:
                status = "accepted" if any([notify(device, key) for device in devices]) else "failed"
        PaymentNotice.objects.filter(pk=notice.pk).update(push_status=status)
