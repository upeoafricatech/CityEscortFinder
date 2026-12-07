import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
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

    def __str__(self):
        return self.name

    @property
    def bonus_days(self):
        if self.audience == self.Audience.INDIVIDUAL and self.directory_tier in self.DirectoryTier.values:
            return self.BONUS_DAYS
        return 0


class MembershipRate(models.Model):
    plan = models.ForeignKey(
        MembershipPlan, on_delete=models.PROTECT, related_name="rates"
    )
    country = models.ForeignKey("locations.Country", on_delete=models.PROTECT)
    duration_days = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    published = models.BooleanField(default=False)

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

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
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
        if not self.currency:
            self.currency = self.subscription.country.currency
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.reference


class BillingConfiguration(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    mpesa_till = models.CharField(
        max_length=12, blank=True,
        validators=[RegexValidator(r"^[0-9]{5,12}$", "Enter a valid M-Pesa Till number.")],
    )
    mpesa_enabled = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="single_billing_configuration"),
            models.CheckConstraint(
                condition=models.Q(mpesa_enabled=False) | ~models.Q(mpesa_till=""),
                name="mpesa_till_required_when_enabled",
            ),
        ]


class OfflinePaymentSubmission(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rate = models.ForeignKey(MembershipRate, null=True, on_delete=models.SET_NULL)
    reference = models.CharField(max_length=20)
    till_number = models.CharField(max_length=12)
    plan_name = models.CharField(max_length=80)
    term_days = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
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


class DarajaSandboxPayment(models.Model):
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
        indexes = [models.Index(fields=["status", "next_check_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["owner"], condition=models.Q(status__in=["starting", "pending"]),
                name="one_pending_daraja_sandbox_payment",
            ),
        ]
