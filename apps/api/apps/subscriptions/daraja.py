import base64
import json
from datetime import timedelta
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import is_member_account
from apps.profiles.models import Profile

from .manual_payment import record_membership_receipt
from .models import DarajaSandboxConfiguration, DarajaSandboxPayment

SANDBOX_URL = "https://sandbox.safaricom.co.ke"
CHECK_INTERVAL = timedelta(seconds=30)
ATTEMPT_LIFETIME = timedelta(hours=2)
DECLINED_CODES = {"1", "17", "1032", "1037", "2001"}


class DarajaError(Exception):
    pass


def sandbox_enabled():
    return settings.PAYMENT_SANDBOX_MODE and settings.APP_ENV != "production"


def encryption():
    if not sandbox_enabled() or not settings.DARAJA_SANDBOX_KEY:
        return None
    try:
        return Fernet(settings.DARAJA_SANDBOX_KEY)
    except (TypeError, ValueError):
        return None


def callback_origin():
    if not sandbox_enabled():
        return ""
    origin = settings.DARAJA_SANDBOX_CALLBACK_ORIGIN.rstrip("/")
    try:
        parsed = urlsplit(origin)
        if (
            parsed.scheme == "https" and parsed.hostname and "." in parsed.hostname
            and not (parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password)
            and parsed.port in {None, 443} and not any(char.isspace() for char in origin)
        ):
            return origin
    except ValueError:
        pass
    return ""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def call_sandbox(path, headers, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = Request(SANDBOX_URL + path, data=data, headers=headers)
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            result = json.loads(response.read(65536))
    except (OSError, URLError, ValueError) as error:
        raise DarajaError("Safaricom sandbox could not verify the request. Check the sandbox settings or try again.") from error
    if not isinstance(result, dict):
        raise DarajaError("Safaricom returned an unexpected response.")
    return result


class DarajaSandbox:
    def __init__(self, credentials):
        self.credentials = credentials
        self.shortcode = credentials["shortcode"]

    def token(self):
        credentials = self.credentials
        basic = base64.b64encode(f"{credentials['consumer_key']}:{credentials['consumer_secret']}".encode()).decode()
        result = call_sandbox("/oauth/v1/generate?grant_type=client_credentials", {"Authorization": f"Basic {basic}"})
        token = result.get("access_token")
        if not isinstance(token, str) or not token or not token.isascii() or any(char.isspace() for char in token):
            raise DarajaError("Safaricom did not return a valid sandbox access token.")
        return token

    def request(self, path, payload):
        stamp = timezone.now().astimezone(ZoneInfo("Africa/Nairobi")).strftime("%Y%m%d%H%M%S")
        password = base64.b64encode(f"{self.shortcode}{self.credentials['passkey']}{stamp}".encode()).decode()
        return call_sandbox(
            path,
            {"Authorization": f"Bearer {self.token()}", "Content-Type": "application/json"},
            {"BusinessShortCode": self.shortcode, "Password": password, "Timestamp": stamp, **payload},
        )

    def push(self, payment, phone):
        callback = reverse("daraja-sandbox-callback", args=[payment.pk], urlconf="config.urls")
        return self.request("/mpesa/stkpush/v1/processrequest", {
            "TransactionType": "CustomerPayBillOnline", "Amount": int(payment.amount),
            "PartyA": phone, "PartyB": self.shortcode, "PhoneNumber": phone,
            "CallBackURL": callback_origin() + callback,
            "AccountReference": payment.pk.hex[:12], "TransactionDesc": "Test renewal",
        })

    def query(self, payment):
        return self.request("/mpesa/stkpushquery/v1/query", {"CheckoutRequestID": payment.checkout_id})


def configured_sandbox():
    cipher = encryption()
    if cipher is None:
        return None
    config = DarajaSandboxConfiguration.objects.filter(pk=1).first()
    if config is None:
        return None
    try:
        return DarajaSandbox(json.loads(cipher.decrypt(bytes(config.credentials))))
    except (InvalidToken, KeyError, TypeError, ValueError):
        return None


def start_payment(sandbox, member, rate, phone):
    amount = rate.price_at(timezone.now())
    if not (sandbox_enabled() and callback_origin() and member and is_member_account(member)
            and member.email.endswith("@example.test") and rate.country_id == "KE"
            and amount > 0 and amount == int(amount)):
        raise DarajaError("Use a Kenya test member, a whole-shilling rate, and a configured sandbox callback.")
    payment, created = DarajaSandboxPayment.objects.get_or_create(
        owner=member, status__in=(DarajaSandboxPayment.Status.STARTING, DarajaSandboxPayment.Status.PENDING),
        defaults={"plan": rate.plan, "plan_name": rate.plan.name, "amount": amount, "term_days": rate.duration_days},
    )
    if not created:
        raise DarajaError("This test member already has a payment awaiting confirmation.")
    try:
        result = sandbox.push(payment, phone)
        checkout, merchant = result.get("CheckoutRequestID"), result.get("MerchantRequestID")
        if (str(result.get("ResponseCode")) != "0"
                or not isinstance(checkout, str) or not 1 <= len(checkout) <= 100
                or not isinstance(merchant, str) or not 1 <= len(merchant) <= 100):
            raise DarajaError("Safaricom did not accept the sandbox payment request.")
    except DarajaError:
        payment.status = DarajaSandboxPayment.Status.REVIEW
        payment.save(update_fields=["status"])
        raise
    payment.checkout_id = checkout
    payment.merchant_request_id = merchant
    payment.status = DarajaSandboxPayment.Status.PENDING
    payment.next_check_at = timezone.now() + CHECK_INTERVAL
    payment.save(update_fields=["checkout_id", "merchant_request_id", "status", "next_check_at"])
    return payment


def reconcile_payment(payment, sandbox):
    result = sandbox.query(payment)
    if (
        str(result.get("ResponseCode")) != "0"
        or result.get("CheckoutRequestID") != payment.checkout_id
        or result.get("MerchantRequestID") != payment.merchant_request_id
    ):
        return
    code = str(result.get("ResultCode"))
    if code == "0":
        settle_payment(payment)
    elif code in DECLINED_CODES:
        DarajaSandboxPayment.objects.filter(pk=payment.pk, status=DarajaSandboxPayment.Status.PENDING).update(
            status=DarajaSandboxPayment.Status.FAILED, next_check_at=None
        )


@transaction.atomic
def settle_payment(payment):
    if not sandbox_enabled():
        return
    user = get_user_model().objects.select_for_update().filter(pk=payment.owner_id).first()
    payment = DarajaSandboxPayment.objects.select_for_update().filter(pk=payment.pk).first()
    if not payment or payment.status != DarajaSandboxPayment.Status.PENDING:
        return
    profile = Profile.objects.available().select_for_update(of=("self",)).filter(
        owner=user, city__region__country_id="KE",
    ).exclude(moderation_status=Profile.Moderation.RESTRICTED).first()
    if not (user and is_member_account(user) and user.email.endswith("@example.test") and profile and payment.plan_id):
        payment.status = DarajaSandboxPayment.Status.REVIEW
        payment.save(update_fields=["status"])
        return
    now = timezone.now()
    payment.receipt = record_membership_receipt(
        owner_id=user.pk, country_id="KE", plan_id=payment.plan_id, term_days=payment.term_days,
        amount=payment.amount, reference=f"DARAJA-SBX-{payment.checkout_id}", now=now, paid_at=now,
        credit_until=profile.publication_override_ends_at if profile.has_publication_override(now) else None,
    )
    if profile.publication_payment_override:
        profile.publication_payment_override = False
        profile.publication_override_ends_at = None
        profile.save(update_fields=["publication_payment_override", "publication_override_ends_at", "updated_at"])
    payment.status = DarajaSandboxPayment.Status.CONFIRMED
    payment.next_check_at = None
    payment.save(update_fields=["receipt", "status", "next_check_at"])
