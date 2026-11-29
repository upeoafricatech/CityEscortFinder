from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class MembershipPlan(models.Model):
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

    class Meta:
        ordering = ["display_order", "name"]

    def __str__(self):
        return self.name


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
