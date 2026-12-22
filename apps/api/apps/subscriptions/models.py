import uuid
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone


class BillingPreferences(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    billing_name = models.CharField(max_length=120, blank=True)
    receipt_email = models.EmailField(blank=True)


class MembershipPlan(models.Model):
    BONUS_DAYS = 3
    class Audience(models.TextChoices):
        INDIVIDUAL = "individual", "Individual"
        ORGANISATION = "organisation", "Organisation"

    class DirectoryTier(models.TextChoices):
        VIP = "vip", "VIP"
        VVIP = "vvip", "VVIP"

    class Accent(models.TextChoices):
        DEFAULT = "", "Default"
        ROSE = "rose", "Rose"
        PLUM = "plum", "Plum"
        TEAL = "teal", "Teal"
        GOLD = "gold", "Gold"

    features = models.JSONField(null=True, blank=True, default=None)
    accent = models.CharField(max_length=8, choices=Accent, blank=True, default="")
    offer_title = models.CharField(max_length=100, blank=True)
    discount_percent = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(90)])
    offer_starts_at = models.DateTimeField(null=True, blank=True)
    offer_ends_at = models.DateTimeField(null=True, blank=True)

    directory_tier = models.CharField(max_length=4, choices=DirectoryTier, blank=True)
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    audience = models.CharField(
        max_length=12, choices=Audience, default=Audience.INDIVIDUAL
    )
    summary = models.CharField(max_length=240)
    display_order = models.PositiveSmallIntegerField(default=0)
    featured = models.BooleanField(default=False)
    published = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["display_order", "name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(discount_percent=0) | models.Q(
                    discount_percent__lte=90,
                    offer_starts_at__isnull=False, offer_ends_at__isnull=False,
                    offer_ends_at__gt=models.F("offer_starts_at"),
                ),
                name="valid_membership_offer",
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def display_features(self):
        if self.features is not None:
            return self.features
        if self.audience == self.Audience.ORGANISATION:
            return ["One business listing in the Agencies directory", "Agency description and location", "Optional business website link"]
        placement = {
            "vip": "VIP directory and homepage priority",
            "vvip": "VVIP directory and placement above VIP",
        }
        return [
            placement.get(self.directory_tier, "Standard city directory placement" if self.slug == "regular" else "City directory listing"),
            "Edit your profile from your account",
            "Pause visibility at any time",
        ]

    def active_offer(self, at):
        return (
            self.discount_percent > 0 and self.offer_starts_at and self.offer_ends_at
            and self.offer_starts_at <= at < self.offer_ends_at
        )

    @property
    def bonus_days(self):
        if self.audience == self.Audience.INDIVIDUAL and self.directory_tier in self.DirectoryTier.values:
            return self.BONUS_DAYS
        return 0


class MembershipRate(models.Model):
    @classmethod
    def catalog_rates(cls):
        # Keep historical and staff records intact, but only offer monthly agency terms.
        return cls.objects.filter(archived=False, plan__archived=False).filter(
            models.Q(plan__audience=MembershipPlan.Audience.INDIVIDUAL)
            | models.Q(duration_days=30)
        )

    plan = models.ForeignKey(
        MembershipPlan, on_delete=models.PROTECT, related_name="rates"
    )
    country = models.ForeignKey("locations.Country", on_delete=models.PROTECT)
    duration_days = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    published = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["country_id", "duration_days"]
        constraints = [
            models.UniqueConstraint(
                fields=["plan", "country", "duration_days"],
                name="unique_membership_rate",
            ),
            models.CheckConstraint(
                condition=models.Q(duration_days__gt=0, amount__gte=0),
                name="valid_membership_rate",
            ),
        ]

    @property
    def current_price(self):
        return self.price_at(timezone.now())

    def price_at(self, at):
        if not self.amount or not self.plan.active_offer(at):
            return self.amount
        discounted = self.amount * (100 - self.plan.discount_percent) / 100
        return max(Decimal("0.01"), discounted.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    def __str__(self):
        return f"{self.plan} / {self.country_id} / {self.duration_days} days"


class Subscription(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        ACTIVE = "active"
        EXPIRED = "expired"
        CANCELLED = "cancelled"
        FAILED = "failed"
        REFUNDED = "refunded"
        SUSPENDED = "suspended"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    country = models.ForeignKey("locations.Country", on_delete=models.PROTECT)
    plan = models.ForeignKey(
        MembershipPlan, null=True, blank=True, on_delete=models.PROTECT
    )
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")),
                name="subscription_dates_ordered",
            ),
        ]
        indexes = [models.Index(fields=["owner", "country", "status", "ends_at"])]


class MembershipReceipt(models.Model):
    issuer_name = models.CharField(max_length=100, blank=True, editable=False)
    issuer_email = models.EmailField(blank=True, editable=False)
    issued_plan = models.CharField(max_length=80, blank=True, editable=False)
    recorded_method = models.CharField(max_length=32, null=True, editable=False)
    subscription = models.OneToOneField(
        Subscription, on_delete=models.PROTECT, related_name="receipt"
    )
    reference = models.CharField(max_length=120, unique=True)
    currency = models.CharField(max_length=3, editable=False)
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    paid_at = models.DateTimeField(default=timezone.now, db_index=True)
    term_days = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    refunded_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    refunded_at = models.DateTimeField(null=True, blank=True, db_index=True)
    bonus_claimed_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["-paid_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0, term_days__gt=0),
                name="receipt_positive_term_and_amount",
            ),
            models.CheckConstraint(
                condition=models.Q(refunded_amount=0, refunded_at__isnull=True)
                | models.Q(
                    refunded_amount__gt=0,
                    refunded_amount__lte=models.F("amount"),
                    refunded_at__isnull=False,
                    refunded_at__gte=models.F("paid_at"),
                ),
                name="receipt_consistent_refund",
            ),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding:
            from apps.accounts.models import PlatformSettings

            issuer = PlatformSettings.objects.filter(pk=1).values("operator_name", "support_email").first() or {}
            self.issuer_name = issuer.get("operator_name", "")
            self.issuer_email = issuer.get("support_email", "")
            self.issued_plan = self.subscription.plan.name if self.subscription.plan_id else "Membership"
        if not self.currency:
            self.currency = self.subscription.country.currency
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.reference


PAYBILL_ACCOUNT_PATTERN = r"\A(?:[0-9]{4,32}|[A-Za-z][A-Za-z0-9]{2,30}#)\Z"


class TaxDocumentLink(models.Model):
    """Private bookkeeping pointer to a separately issued document, never an invoice."""
    receipt = models.ForeignKey(MembershipReceipt, null=True, on_delete=models.PROTECT)
    capacity = models.ForeignKey("locations.AgencyCapacityRequest", null=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=10, choices=[("invoice", "Invoice"), ("credit", "Credit note")])
    number = models.CharField(max_length=80, unique=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(receipt__isnull=False, capacity__isnull=True, kind__in=["invoice", "credit"])
                           | models.Q(receipt__isnull=True, capacity__isnull=False, kind="invoice")),
                name="tax_document_source",
            ),
            models.UniqueConstraint(fields=["receipt", "kind"], name="one_tax_link_per_receipt_kind"),
            models.UniqueConstraint(fields=["capacity", "kind"], name="one_tax_link_per_capacity_kind"),
        ]


class BillingConfiguration(models.Model):
    support_whatsapp = models.CharField(max_length=16, blank=True, validators=[
        RegexValidator(r"^\+[1-9][0-9]{7,14}$", "Use an international number starting with +.")
    ])
    method_icons = models.JSONField(default=dict, blank=True)
    offline_enabled = models.BooleanField(default=False)
    offline_instructions = models.CharField(max_length=500, blank=True)
    live_stk_enabled = models.BooleanField(default=False)
    stk_enabled = models.BooleanField(default=False)
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    mpesa_till = models.CharField(
        max_length=12, blank=True,
        validators=[RegexValidator(r"^[0-9]{5,12}$", "Enter a valid M-Pesa Till number.")],
    )
    mpesa_enabled = models.BooleanField(default=False)
    paybill_number = models.CharField(max_length=12, blank=True, validators=[
        RegexValidator(r"^[0-9]{5,12}$", "Enter the bank-issued PayBill number."),
    ])
    paybill_account = models.CharField(max_length=32, blank=True, validators=[
        RegexValidator(PAYBILL_ACCOUNT_PATTERN, "Enter a 4–32 digit account number or a bank shortcode ending in #."),
    ])
    absa_enabled = models.BooleanField(default=False)
    absa_account = models.CharField(max_length=32, blank=True, validators=[
        RegexValidator(r"^[0-9]{6,32}\Z", "Use the full numeric bank account, including leading zeros."),
    ])
    absa_beneficiary = models.CharField(max_length=120, blank=True)
    paybill_enabled = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="single_billing_configuration"),
            models.CheckConstraint(
                condition=models.Q(paybill_enabled=False) | (~models.Q(paybill_number="") & ~models.Q(paybill_account="")),
                name="paybill_destination_required",
            ),
            models.CheckConstraint(
                condition=models.Q(absa_enabled=False) | (~models.Q(absa_account="") & ~models.Q(absa_beneficiary="")),
                name="absa_destination_required",
            ),
            models.CheckConstraint(
                condition=models.Q(mpesa_enabled=False) | ~models.Q(mpesa_till=""),
                name="mpesa_till_required_when_enabled",
            ),
        ]


class OfflinePaymentSubmission(models.Model):
    absa_account = models.CharField(max_length=32, blank=True)
    absa_beneficiary = models.CharField(max_length=120, blank=True)
    offline_instructions = models.CharField(max_length=500, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(max_length=200, blank=True)

    @property
    def channel(self):
        if self.absa_account:
            return "Absa"
        if self.offline_instructions:
            return "Offline"
        return "PayBill" if self.paybill_account else "Till"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rate = models.ForeignKey(MembershipRate, null=True, on_delete=models.SET_NULL)
    reference = models.CharField(max_length=20)
    till_number = models.CharField(max_length=12)
    paybill_account = models.CharField(max_length=32, blank=True)
    plan_name = models.CharField(max_length=80)
    term_days = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    submitted_at = models.DateTimeField(auto_now_add=True)

    @classmethod
    def with_receipt_status(cls):
        matching = MembershipReceipt.objects.filter(
            reference=models.OuterRef("reference"), subscription__owner_id=models.OuterRef("owner_id"),
            subscription__plan_id=models.OuterRef("rate__plan_id"), subscription__country_id="KE",
            amount=models.OuterRef("amount"), term_days=models.OuterRef("term_days"), currency="KES",
        )
        return cls.objects.annotate(confirmed=models.Exists(matching))

    class Meta:
        indexes = [models.Index(fields=["-submitted_at", "-id"], name="finance_latest_refs")]
        constraints = [
            models.UniqueConstraint(fields=["owner", "reference"], name="unique_owner_till_reference"),
        ]


class DarajaSandboxConfiguration(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    credentials = models.BinaryField(editable=False)
    connection_checked_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="single_daraja_sandbox_configuration"),
        ]


class PushDevice(models.Model):
    session = models.ForeignKey("sessions.Session", on_delete=models.CASCADE, null=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    endpoint = models.CharField(max_length=1500, unique=True)
    updated_at = models.DateTimeField(auto_now=True)


class PaymentNotice(models.Model):
    reminder_rate = models.ForeignKey(MembershipRate, null=True, on_delete=models.SET_NULL)
    push_status = models.CharField(max_length=16, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    event = models.CharField(max_length=96, unique=True)
    title = models.CharField(max_length=100)
    message = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True)

    def save(self, *args, **kwargs):
        if self._state.adding and not self.push_status:
            subscribed = settings.WEB_PUSH_PRIVATE_KEY and PushDevice.objects.filter(
                owner_id=self.owner_id, session__expire_date__gt=timezone.now(),
            ).exists()
            self.push_status = "queued" if subscribed else "inbox"
        super().save(*args, **kwargs)

    class Meta:
        indexes = [models.Index(fields=["owner", "created_at"]),
                   models.Index(fields=["push_status", "id"], name="finance_push_queue")]


class DarajaSandboxPayment(models.Model):
    # Existing attempts predate live mode and must always stay in the sandbox.
    is_sandbox = models.BooleanField(default=True)
    shortcode = models.CharField(max_length=12, blank=True)
    checked_at = models.DateTimeField(null=True)
    check_count = models.PositiveIntegerField(default=0)
    provider_confirmed_at = models.DateTimeField(null=True, editable=False)
    closed_by_id = models.UUIDField(null=True, editable=False)
    closed_at = models.DateTimeField(null=True, editable=False)

    @classmethod
    def current_environment(cls):
        return cls.objects.filter(is_sandbox=settings.APP_ENV != "production")

    @classmethod
    def unresolved(cls, owner):
        return cls.current_environment().filter(owner=owner, status__in=["starting", "pending", "review"])

    class Status(models.TextChoices):
        STARTING = "starting", "Sending request"
        PENDING = "pending", "Awaiting Daraja"
        CONFIRMED = "confirmed", "Confirmed"
        FAILED = "failed", "Declined or cancelled"
        REVIEW = "review", "Unconfirmed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    plan = models.ForeignKey(MembershipPlan, null=True, on_delete=models.SET_NULL)
    plan_name = models.CharField(max_length=80)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    term_days = models.PositiveSmallIntegerField()
    checkout_id = models.CharField(max_length=100, null=True, unique=True)
    merchant_request_id = models.CharField(max_length=100, blank=True)
    receipt = models.OneToOneField(MembershipReceipt, null=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=10, choices=Status, default=Status.STARTING)
    next_check_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["status", "next_check_at"]),
                   models.Index(fields=["is_sandbox", "-created_at"], name="finance_latest_stk")]
        constraints = [
            models.UniqueConstraint(
                fields=["owner"], condition=models.Q(status__in=["starting", "pending"]),
                name="one_pending_daraja_sandbox_payment",
            ),
        ]
