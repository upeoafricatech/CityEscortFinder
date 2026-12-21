"""Password first. Never establish an authenticated session before the second factor."""
import base64
import secrets
import time
from smtplib import SMTPException

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.hashes import SHA1
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from django.conf import settings
from django.contrib.auth import login
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from apps.accounts.models import ConsoleAccess, User
from apps.activity.models import ActivityEvent

from .staff_access import (
    STAFF_SESSION,
    OwnerAuthenticationForm,
    console_role,
    eligible_owner,
)

PENDING = "console_challenge"
PROOF = "console_mfa_at"


def audit(user, operation):
    ActivityEvent.objects.create(source="staff", actor_key=user.pk.hex, action="request",
                                 operation=operation, resource="console.security", record_key=str(user.pk))


def limited(request, key, maximum):
    remote = request.META.get("HTTP_X_FORWARDED_FOR" if settings.PRODUCTION else "REMOTE_ADDR", "")
    for value, limit in ((remote, 30), (key, maximum)):
        name = "console:" + salted_hmac("console.limit", value).hexdigest()
        if not cache.add(name, 1, 300) and cache.incr(name) > limit:
            return True
    return False


def locked():
    return HttpResponse("Too many attempts. Try again in five minutes.", status=429)


def valid_proof(request):
    if not settings.CONSOLE_MFA:
        return True
    proof = request.session.get(PROOF, 0)
    return 0 <= time.time() - proof < 8 * 3600 and request.session.get("console_role") == console_role(request.user)


@never_cache
@sensitive_post_parameters()
@csrf_protect
@require_http_methods(["GET", "POST"])
def sign_in(request, site):
    form = OwnerAuthenticationForm(request, data=request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if limited(request, "password:" + request.POST.get("username", "").strip().lower(), 8):
            return locked()
        if form.is_valid():
            user = form.get_user()
            request.session.flush()
            challenge = {"user": str(user.pk), "start": time.time(), "hash": user.get_session_auth_hash(),
                         "role": console_role(user)}
            if not getattr(getattr(user, "console", None), "authenticator", ""):
                code = f"{secrets.randbelow(100000000):08}"
                challenge["email"] = salted_hmac("console.enroll", code).hexdigest()
                try:
                    send_mail("Console authenticator setup", f"Your setup code is {code}. It expires in five minutes.",
                              settings.DEFAULT_FROM_EMAIL, [user.email])
                except (SMTPException, OSError):
                    return HttpResponse("Unable to deliver setup code. Contact the administrator.", status=503)
            request.session[PENDING] = challenge
            return redirect("console-factor")
    return render(request, site.login_template, {**site.each_context(request), "form": form})


def check_code(secret, code, last_step):
    # Standard six-digit authenticator profile. Consume the time step under a database lock.
    totp = TOTP(secret, 6, SHA1(), 30)
    step = int(time.time()) // 30
    for candidate in (step, step - 1, step + 1):
        if candidate > last_step and constant_time_compare(totp.generate(candidate * 30), code.encode()):
            return candidate
    return None


@never_cache
@sensitive_post_parameters()
@csrf_protect
@require_http_methods(["GET", "POST"])
@transaction.atomic
def factor(request):
    pending = request.session.get(PENDING)
    if not settings.CONSOLE_MFA or not pending or not 0 <= time.time() - pending["start"] < 300:
        return redirect("admin:login")
    user = User.objects.select_for_update().filter(pk=pending["user"]).first()
    if (not user or not eligible_owner(user) or pending["role"] != console_role(user)
            or not constant_time_compare(pending["hash"], user.get_session_auth_hash())):
        return redirect("admin:login")
    access, _ = ConsoleAccess.objects.get_or_create(user=user, defaults={"role": console_role(user)})
    cipher = Fernet(settings.CONSOLE_MFA_KEY)
    context = {"site_header": settings.APP_NAME, "email_step": "email" in pending}
    if request.method == "POST":
        if limited(request, "factor:" + user.pk.hex, 6):
            return locked()
        code = request.POST.get("code", "").strip()
        if context["email_step"]:
            if constant_time_compare(pending["email"], salted_hmac("console.enroll", code).hexdigest()):
                del pending["email"]
                pending["seed"] = cipher.encrypt(secrets.token_bytes(20)).decode()
                request.session[PENDING] = pending
                return redirect("console-factor")
        elif access.authenticator or pending.get("seed"):
            token = access.authenticator or pending["seed"]
            try:
                step = check_code(cipher.decrypt(token.encode()), code, access.last_step)
            except InvalidToken:
                return HttpResponse("Authenticator unavailable. Contact the administrator.", status=503)
            if step is not None:
                if not access.authenticator:
                    access.authenticator = token
                    access.enrolled_at = timezone.now()
                    audit(user, "Authenticator enrolled")
                access.last_step = step
                access.save()
                request.session.flush()
                login(request, user, backend="django.contrib.auth.backends.ModelBackend")
                request.session[STAFF_SESSION] = str(user.pk)
                request.session[PROOF] = time.time()
                request.session["console_role"] = access.role
                request.session.set_expiry(8 * 3600)
                audit(user, "Authenticator sign-in")
                return redirect("admin:index")
        audit(user, "Factor rejected")
        context["error"] = "Invalid or already used code. Try a fresh code."
    if pending.get("seed") and not access.authenticator:
        context["secret"] = base64.b32encode(cipher.decrypt(pending["seed"].encode())).decode()
    return render(request, "admin/factor.html", context)
