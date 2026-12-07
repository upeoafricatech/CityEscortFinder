import base64
import hashlib
import json
from http.client import HTTPException, HTTPSConnection
from secrets import compare_digest, token_urlsafe
from time import time
from urllib.parse import urlencode

import jwt
from django.conf import settings
from django.contrib.auth import login
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response

from .models import User
from .onboarding import PlanChoice
from .roles import is_member_account
from .views import AccountEndpoint, send_account_link, validate_signup_consent

SESSION_KEY = "google_login"
CREDENTIAL_SESSION_KEY = "google_credential"
MAX_AGE = 600
GOOGLE_KEYS = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", timeout=5)


class GoogleStartSerializer(serializers.Serializer):
    register = serializers.BooleanField(default=False)
    adult_policy = serializers.BooleanField(default=False)
    terms_accepted = serializers.BooleanField(default=False)
    selection = PlanChoice(required=False)

    def validate(self, attrs):
        if attrs["register"]:
            validate_signup_consent(attrs)
        return attrs


class GoogleStartResponse(serializers.Serializer):
    url = serializers.URLField()


class GooglePrepareResponse(serializers.Serializer):
    client_id = serializers.CharField()
    nonce = serializers.CharField()


class GooglePrepare(AccountEndpoint):
    serializer_class = GoogleStartSerializer

    @extend_schema(responses=GooglePrepareResponse)
    def post(self, request):
        if not settings.GOOGLE_CLIENT_ID:
            return Response({"detail": "Google sign-in is unavailable."}, status=503)
        if request.user.is_authenticated:
            return Response({"detail": "You’re already signed in."}, status=409)
        values = self.validated(request)
        nonce = token_urlsafe(32)
        request.session[CREDENTIAL_SESSION_KEY] = {
            "nonce": nonce,
            "started": int(time()),
            "register": values["register"],
            "terms_accepted": values["terms_accepted"],
            "selection": values.get("selection"),
        }
        return Response({"client_id": settings.GOOGLE_CLIENT_ID, "nonce": nonce})


class CredentialSerializer(serializers.Serializer):
    credential = serializers.CharField(max_length=8192)


class CredentialResponse(serializers.Serializer):
    next = serializers.CharField()


class GoogleCredential(AccountEndpoint):
    serializer_class = CredentialSerializer

    @extend_schema(responses=CredentialResponse)
    def post(self, request):
        if request.user.is_authenticated:
            return Response({"detail": "You’re already signed in."}, status=409)
        if not settings.GOOGLE_CLIENT_ID:
            return Response({"detail": "Google sign-in is unavailable."}, status=503)
        flow = request.session.get(CREDENTIAL_SESSION_KEY)
        if not flow or time() - flow["started"] > MAX_AGE:
            return Response({"reason": "restart"}, status=400)
        token = self.validated(request)["credential"]
        try:
            key = GOOGLE_KEYS.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                key.key,
                algorithms=["RS256"],
                audience=settings.GOOGLE_CLIENT_ID,
                leeway=30,
                options={"require": ["iss", "iat", "exp", "sub", "aud", "nonce"]},
            )
            subject, email = validated_identity(claims, flow["nonce"])
        except (
            jwt.PyJWTError,
            KeyError,
            ValueError,
            TypeError,
            OSError,
            ValidationError,
        ):
            return Response({"reason": "failed"}, status=400)
        if not cache.add(f"google-nonce:{flow['nonce']}", True, MAX_AGE):
            return Response({"reason": "restart"}, status=400)
        request.session.pop(CREDENTIAL_SESSION_KEY, None)
        trusted_email = email.endswith("@gmail.com") or bool(claims.get("hd"))
        target, error = complete_sign_in(request, flow, subject, email, trusted_email)
        if error:
            return Response({"reason": error}, status=400)
        return Response({"next": target})


class GoogleStart(AccountEndpoint):
    serializer_class = GoogleStartSerializer

    @extend_schema(responses=GoogleStartResponse)
    def post(self, request):
        if not (settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET):
            return Response(
                {"detail": "Google sign-in is unavailable. Continue with email."},
                status=503,
            )
        if request.user.is_authenticated:
            return Response(
                {"detail": "You’re already signed in. Open your account to continue."},
                status=409,
            )
        values = self.validated(request)
        state, nonce, verifier = (token_urlsafe(32) for _ in range(3))
        request.session[SESSION_KEY] = {
            "state": state,
            "nonce": nonce,
            "verifier": verifier,
            "started": int(time()),
            "register": values["register"],
            "terms_accepted": values["terms_accepted"],
            "selection": values.get("selection"),
        }
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        params = urlencode(
            {
                "client_id": settings.GOOGLE_CLIENT_ID,
                "redirect_uri": redirect_uri(),
                "response_type": "code",
                "scope": "openid email",
                "state": state,
                "nonce": nonce,
                "code_challenge": challenge.rstrip(b"=").decode(),
                "code_challenge_method": "S256",
            }
        )
        return Response(
            {"url": "https://accounts.google.com/o/oauth2/v2/auth?" + params}
        )


def redirect_uri():
    return settings.APP_BASE_URL + reverse("google-callback")


def exchange_claims(code, verifier):
    # OIDC Core 3.1.3.7 permits TLS issuer validation for a token received directly
    # from the configured token endpoint. Browser-supplied tokens are never accepted.
    connection = HTTPSConnection("oauth2.googleapis.com", timeout=8)
    try:
        body = urlencode(
            {
                "code": code,
                "code_verifier": verifier,
                "grant_type": "authorization_code",
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": redirect_uri(),
            }
        )
        connection.request(
            "POST",
            "/token",
            body,
            {"Content-Type": "application/x-www-form-urlencoded"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("Google token exchange failed")
        token = json.loads(response.read(65536))["id_token"]
        _, payload, _ = token.split(".")
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    finally:
        connection.close()


def validated_identity(claims, nonce):
    if not isinstance(claims, dict):
        raise ValueError("Invalid Google identity claims")
    audience = claims.get("aud")
    client_id = settings.GOOGLE_CLIENT_ID
    current = time()
    issued = claims.get("iat")
    expires = claims.get("exp")
    if (
        claims.get("iss") not in ("https://accounts.google.com", "accounts.google.com")
        or audience not in (client_id, [client_id])
        or claims.get("azp", client_id) != client_id
        or claims.get("nonce") != nonce
        or type(issued) is not int
        or not current - MAX_AGE <= issued <= current + 60
        or type(expires) is not int
        or expires <= current
        or claims.get("email_verified") is not True
    ):
        raise ValueError("Invalid Google identity claims")
    subject, email = claims["sub"], claims["email"]
    if (
        not isinstance(subject, str)
        or not 1 <= len(subject) <= 255
        or not isinstance(email, str)
    ):
        raise ValueError("Invalid Google identity")
    if len(email) > 254:
        raise ValueError("Email is too long")
    validate_email(email)
    return subject, email.lower()


@require_GET
def google_callback(request):
    flow = request.session.pop(SESSION_KEY, None)
    code = request.GET.get("code", "")
    state = request.GET.get("state", "")
    start_page = "/auth/register" if flow and flow["register"] else "/auth/login"

    def failed(reason):
        query = {"google": reason}
        if flow and flow["selection"]:
            query.update(flow["selection"])
        return redirect(f"{start_page}?{urlencode(query)}")

    if (
        not flow
        or not state.isascii()
        or not compare_digest(flow["state"], state)
        or time() - flow["started"] > MAX_AGE
        or not code
        or len(code) > 4096
        or request.user.is_authenticated
        or not settings.GOOGLE_CLIENT_ID
        or not settings.GOOGLE_CLIENT_SECRET
    ):
        return failed("restart")
    try:
        subject, email = validated_identity(
            exchange_claims(code, flow["verifier"]), flow["nonce"]
        )
    except (KeyError, ValueError, TypeError, HTTPException, OSError, ValidationError):
        return failed("failed")
    target, error = complete_sign_in(request, flow, subject, email)
    return failed(error) if error else redirect(target)


def complete_sign_in(request, flow, subject, email, trusted_email=True):
    try:
        with transaction.atomic():
            user = User.objects.filter(google_subject=subject).first()
            created = False
            if user is None:
                if User.objects.filter(email__iexact=email).exists():
                    return None, "email"
                if not flow["register"]:
                    return None, "register"
                if not flow.get("terms_accepted"):
                    return None, "restart"
                acknowledged = timezone.now()
                user = User.objects.create_user(
                    email,
                    google_subject=subject,
                    email_verified_at=acknowledged if trusted_email else None,
                    adult_policy_acknowledged_at=acknowledged,
                    terms_accepted_at=acknowledged,
                )
                created = True
            if not is_member_account(user):
                return None, "failed"
    except IntegrityError:
        return None, "restart"
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    if created and not trusted_email:
        send_account_link(user, verification=True)
    target = (
        "/onboarding" if created else "/checkout" if flow["selection"] else "/dashboard"
    )
    if flow["selection"]:
        target += "?" + urlencode(flow["selection"])
    return target, None
