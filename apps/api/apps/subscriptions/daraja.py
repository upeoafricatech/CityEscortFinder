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
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import is_member_account
from apps.locations.models import MassageAgency
from apps.profiles.models import Profile

from .manual_payment import record_membership_receipt
from .models import (
    DarajaSandboxConfiguration,
    DarajaSandboxPayment,
    MembershipReceipt,
    OfflinePaymentSubmission,
    PaymentNotice,
    Subscription,
)

SANDBOX_URL = "https://sandbox.safaricom.co.ke"
CHECK_INTERVAL = timedelta(seconds=30)
ATTEMPT_LIFETIME = timedelta(hours=2)
DECLINED_CODES = {"1", "17", "1032", "1037", "2001"}


class DarajaError(Exception):
    pass


def sandbox_enabled():
    return settings.PAYMENT_SANDBOX_MODE and settings.APP_ENV != "production"


def live_enabled():
    return settings.APP_ENV == "production" and settings.DARAJA_LIVE_ENABLED and not settings.PAYMENT_SANDBOX_MODE


def configured_provider():
    if live_enabled():
        config = settings.DARAJA_LIVE
        if (all(config.values()) and config["shortcode"].isascii() and config["shortcode"].isdigit()
                and 5 <= len(config["shortcode"]) <= 12 and callback_origin()):
            return LiveDaraja(config)
        return None
    return configured_sandbox() if sandbox_enabled() else None


def encryption():
    if not sandbox_enabled() or not settings.DARAJA_SANDBOX_KEY:
        return None
    try:
        return Fernet(settings.DARAJA_SANDBOX_KEY)
    except (TypeError, ValueError):
        return None


def callback_origin():
    if not (sandbox_enabled() or live_enabled()):
        return ""
    origin = (settings.DARAJA_LIVE_CALLBACK_ORIGIN if live_enabled()
              else settings.DARAJA_SANDBOX_CALLBACK_ORIGIN).rstrip("/")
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
    return _call(SANDBOX_URL, path, headers, payload)


def _call(origin, path, headers, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = Request(origin + path, data=data, headers=headers)
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            result = json.loads(response.read(65536))
    except (OSError, URLError, ValueError) as error:
        raise DarajaError("Safaricom could not verify the request. Check payment status before trying again.") from error
    if not isinstance(result, dict):
        raise DarajaError("Safaricom returned an unexpected response.")
    return result


class DarajaSandbox:
    def __init__(self, credentials):
        self.credentials = credentials
        self.shortcode = credentials["shortcode"]

    def transport(self, path, headers, payload=None):
        return call_sandbox(path, headers, payload)

    def token(self):
        credentials = self.credentials
        basic = base64.b64encode(f"{credentials['consumer_key']}:{credentials['consumer_secret']}".encode()).decode()
        result = self.transport("/oauth/v1/generate?grant_type=client_credentials", {"Authorization": f"Basic {basic}"})
        token = result.get("access_token")
        if not isinstance(token, str) or not token or not token.isascii() or any(char.isspace() for char in token):
            raise DarajaError("Safaricom did not return a valid access token.")
        return token

    def request(self, path, payload):
        stamp = timezone.now().astimezone(ZoneInfo("Africa/Nairobi")).strftime("%Y%m%d%H%M%S")
        password = base64.b64encode(f"{self.shortcode}{self.credentials['passkey']}{stamp}".encode()).decode()
        return self.transport(
            path,
            {"Authorization": f"Bearer {self.token()}", "Content-Type": "application/json"},
            {"BusinessShortCode": self.shortcode, "Password": password, "Timestamp": stamp, **payload},
        )

    def push(self, payment, phone):
        callback = reverse("daraja-sandbox-callback" if payment.is_sandbox else "daraja-live-callback", args=[payment.pk], urlconf="config.urls")
        return self.request("/mpesa/stkpush/v1/processrequest", {
            "TransactionType": "CustomerPayBillOnline", "Amount": int(payment.amount),
            "PartyA": phone, "PartyB": self.shortcode, "PhoneNumber": phone,
            "CallBackURL": callback_origin() + callback,
            "AccountReference": payment.pk.hex[:12], "TransactionDesc": "Test renewal" if payment.is_sandbox else "Membership",
        })

    def query(self, payment):
        return self.request("/mpesa/stkpushquery/v1/query", {"CheckoutRequestID": payment.checkout_id})


class LiveDaraja(DarajaSandbox):
    def transport(self, path, headers, payload=None):
        if not live_enabled():
            raise DarajaError("Live M-Pesa collection is disabled.")
        return _call("https://api.safaricom.co.ke", path, headers, payload)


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


def start_payment(sandbox, member, rate, phone, *, expected_amount=None):
    amount = rate.price_at(timezone.now())
    if expected_amount is not None and amount != expected_amount:
        raise DarajaError("The price changed. Refresh checkout before paying.")
    test = sandbox_enabled()
    if not (callback_origin() and member and is_member_account(member)
            and ((test and member.email.endswith("@example.test") and not isinstance(sandbox, LiveDaraja))
                 or (live_enabled() and isinstance(sandbox, LiveDaraja) and not member.email.endswith("@example.test"))) and rate.country_id == "KE"
            and amount > 0 and amount == int(amount)):
        raise DarajaError("Check the member, Kenya rate and M-Pesa configuration.")
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=member.pk)
        if DarajaSandboxPayment.objects.filter(owner=member, status="review", is_sandbox=test).exists():
            raise DarajaError("An earlier payment needs review. Please contact support before paying again.")
        if OfflinePaymentSubmission.with_receipt_status().filter(
            owner=member, rejected_at__isnull=True, confirmed=False,
        ).exists():
            raise DarajaError("A payment is awaiting verification. Check Billing before paying again.")
        payment, created = DarajaSandboxPayment.objects.get_or_create(
            owner=member, status__in=(DarajaSandboxPayment.Status.STARTING, DarajaSandboxPayment.Status.PENDING),
            defaults={"is_sandbox": test, "shortcode": str(sandbox.shortcode) if isinstance(sandbox.shortcode, str) else "",
                      "plan": rate.plan, "plan_name": rate.plan.name, "amount": amount, "term_days": rate.duration_days},
        )
    if not created:
        raise DarajaError("This member already has a payment awaiting confirmation.")
    try:
        result = sandbox.push(payment, phone)
        checkout, merchant = result.get("CheckoutRequestID"), result.get("MerchantRequestID")
        if (str(result.get("ResponseCode")) != "0"
                or not all(isinstance(value, str) and value.isprintable() and value.strip() == value
                           and 1 <= len(value) <= 100 for value in (checkout, merchant))):
            raise DarajaError("Safaricom did not accept the payment request.")
    except DarajaError:
        finish_attempt(payment, "review", expected="starting")
        raise
    payment.checkout_id = checkout
    payment.merchant_request_id = merchant
    payment.status = DarajaSandboxPayment.Status.PENDING
    payment.next_check_at = timezone.now() + CHECK_INTERVAL
    try:
        with transaction.atomic():
            changed = DarajaSandboxPayment.objects.filter(pk=payment.pk, status="starting").update(
                checkout_id=checkout, merchant_request_id=merchant, status="pending", next_check_at=payment.next_check_at,
            )
            if not changed:
                raise DarajaError("The payment status changed. Check Billing before trying again.")
    except IntegrityError as error:
        finish_attempt(payment, "review", expected="starting")
        raise DarajaError("Payment needs review. Contact support before trying again.") from error
    return payment


@transaction.atomic
def finish_attempt(payment, status, expected="pending", *, closed_by=None):
    rows = DarajaSandboxPayment.objects.filter(pk=payment.pk, status=expected, receipt=None)
    changes = {}
    if status == "failed":
        rows = rows.filter(provider_confirmed_at=None)
    if closed_by:
        changes = {"closed_by_id": closed_by.pk, "closed_at": timezone.now()}
    if rows.update(status=status, next_check_at=None, **changes):
        if status == "review" and DarajaSandboxPayment.objects.filter(
            pk=payment.pk, provider_confirmed_at__isnull=False,
        ).exists():
            PaymentNotice.objects.get_or_create(
                event=f"stk-{payment.pk}-activation", owner_id=payment.owner_id,
                defaults={
                    "title": ("Sandbox · " if payment.is_sandbox else "") + "Payment received",
                    "message": f"{payment.plan_name} · Membership activation needs review. Please do not pay again.",
                },
            )
            return True
        failed = status == "failed"
        PaymentNotice.objects.get_or_create(
            event=f"stk-{payment.pk}-{status}", owner_id=payment.owner_id,
            defaults={
                "title": ("Sandbox · " if payment.is_sandbox else "") + (
                    "M-Pesa payment unsuccessful" if failed else "M-Pesa payment needs review"),
                "message": f"{payment.plan_name} · KES {payment.amount:,.2f}. " + (
                    "The prompt was cancelled or declined. You can try again."
                    if failed else "We could not confirm the payment. Contact support before paying again."),
            },
        )
        return True
    return False


def reconcile_payment(payment, sandbox, *, recheck=False):
    if payment.status != ("review" if recheck else "pending"):
        return
    if (payment.is_sandbox != sandbox_enabled() or not (sandbox_enabled() or live_enabled())
            or (payment.shortcode and payment.shortcode != sandbox.shortcode)):
        return
    if not payment.checkout_id or not payment.merchant_request_id:
        finish_attempt(payment, "review")
        return
    if payment.provider_confirmed_at:
        activate_confirmed(payment, recheck)
        return
    result = sandbox.query(payment)
    if (
        str(result.get("ResponseCode")) != "0"
        or result.get("CheckoutRequestID") != payment.checkout_id
        or result.get("MerchantRequestID") != payment.merchant_request_id
    ):
        return
    code = str(result.get("ResultCode"))
    if code == "0":
        # Persist the debit before attempting to issue membership. Never reverse
        # a provider success because the listing or receipt needs staff attention.
        DarajaSandboxPayment.objects.filter(
            pk=payment.pk, status__in=["pending", "review"], receipt=None,
            checkout_id=payment.checkout_id, merchant_request_id=payment.merchant_request_id,
            provider_confirmed_at=None,
        ).update(provider_confirmed_at=timezone.now())
        activate_confirmed(payment, recheck)
    elif code in DECLINED_CODES:
        finish_attempt(payment, "failed", expected=payment.status)


def activate_confirmed(payment, recheck):
    try:
        settle_payment(payment, recheck=recheck)
    except IntegrityError:
        finish_attempt(payment, "review")


@transaction.atomic
def settle_payment(payment, *, recheck=False):
    # A recorded debit can be activated even while new prompts are paused.
    if payment.is_sandbox != (settings.APP_ENV != "production"):
        return
    user = get_user_model().objects.select_for_update().filter(pk=payment.owner_id).first()
    payment = DarajaSandboxPayment.current_environment().select_for_update().filter(pk=payment.pk).first()
    if (not payment or payment.status != ("review" if recheck else "pending") or payment.receipt_id
            or not payment.provider_confirmed_at or not payment.checkout_id or not payment.merchant_request_id):
        return
    profile = Profile.objects.available().select_for_update(of=("self",)).filter(
        owner=user, city__region__country_id="KE",
    ).exclude(moderation_status=Profile.Moderation.RESTRICTED).first()
    agency = payment.plan_id and payment.plan.audience == "organisation"
    studio = MassageAgency.objects.select_for_update(of=("self",)).filter(
        owner=user, city__region__country_id="KE"
    ).first() if agency else None
    if not (user and is_member_account(user) and user.email.endswith("@example.test") == payment.is_sandbox
            and (studio if agency else profile) and payment.plan_id):
        finish_attempt(payment, "review")
        return
    now = timezone.now()
    reference = ("DARAJA-SBX-" if payment.is_sandbox else "DARAJA-") + payment.checkout_id
    if MembershipReceipt.objects.filter(reference__iexact=reference).exists():
        finish_attempt(payment, "review")
        return
    start = None
    if agency:
        start = Subscription.objects.filter(owner=user, plan__audience="organisation", country_id="KE",
            status="active", ends_at__gt=now).order_by("-ends_at").values_list("ends_at", flat=True).first() or now
    payment.receipt = record_membership_receipt(
        method="M-Pesa Express (test)" if payment.is_sandbox else "M-Pesa Express",
        starts_at=start,
        owner_id=user.pk, country_id="KE", plan_id=payment.plan_id, term_days=payment.term_days,
        amount=payment.amount, reference=reference, now=now, paid_at=payment.provider_confirmed_at,
        credit_until=profile.publication_override_ends_at if not agency and profile.has_publication_override(now) else None,
    )
    if agency and studio.instructions_requested_at:
        studio.instructions_requested_at = None
        studio.save(update_fields=["instructions_requested_at"])
    if not agency and profile.publication_payment_override:
        profile.publication_payment_override = False
        profile.publication_override_ends_at = None
        profile.save(update_fields=["publication_payment_override", "publication_override_ends_at", "updated_at"])
    payment.status = DarajaSandboxPayment.Status.CONFIRMED
    payment.next_check_at = None
    payment.save(update_fields=["receipt", "status", "next_check_at"])
