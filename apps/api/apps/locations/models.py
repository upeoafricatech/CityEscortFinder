import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, URLValidator
from django.db import models
from django.utils import timezone


class Country(models.Model):
    code = models.CharField(max_length=2, primary_key=True)
    name = models.CharField(max_length=80)
    currency = models.CharField(max_length=3)
    division_label = models.CharField(max_length=40, default="Region")
    enabled = models.BooleanField(default=False)
    listed_in_directory = models.BooleanField(default=False)

    class Meta:
        ordering = ["name", "code"]
        verbose_name_plural = "countries"

    def __str__(self):
        return self.name


class Region(models.Model):
    country = models.ForeignKey(
        Country, on_delete=models.PROTECT, related_name="regions"
    )
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["country", "name"], name="region_name_unique"
            )
        ]

    def __str__(self):
        return f"{self.name}, {self.country.code}"


class City(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name="cities")
    name = models.CharField(max_length=100)
    listed_in_directory = models.BooleanField(default=False)

    class Meta:
        ordering = ["name", "id"]
        verbose_name_plural = "cities"
        constraints = [
            models.UniqueConstraint(fields=["region", "name"], name="city_name_unique")
        ]

    def __str__(self):
        return f"{self.name}, {self.region}"


class AreaQuerySet(models.QuerySet):
    def visible(self):
        return self.filter(approved=True).filter(
            models.Q(parent__isnull=True) | models.Q(parent__approved=True)
        )


class Area(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="areas")
    name = models.CharField(max_length=100)
    approved = models.BooleanField(default=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        related_name="local_areas",
        null=True,
        blank=True,
    )

    objects = AreaQuerySet.as_manager()

    @property
    def publicly_visible(self):
        return self.approved and (not self.parent_id or self.parent.approved)

    def clean(self):
        super().clean()
        if self.parent_id:
            parent = Area.objects.filter(pk=self.parent_id).first()
            if parent and (
                parent.pk == self.pk
                or parent.city_id != self.city_id
                or parent.parent_id
            ):
                raise ValidationError(
                    {"parent": "Choose a top-level neighbourhood in this town."}
                )
            if self.local_areas.exists():
                raise ValidationError(
                    {"parent": "Move this neighbourhood's local areas first."}
                )
        if self.local_areas.exclude(city_id=self.city_id).exists():
            raise ValidationError(
                {"city": "This neighbourhood and its local areas must share a town."}
            )
        if self.profile_set.exclude(city_id=self.city_id).exists():
            raise ValidationError(
                {"city": "This location is already used by profiles in another town."}
            )

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["city", "name"], name="area_name_unique")
        ]

    def __str__(self):
        return f"{self.name}, {self.city.name}"


class MassageAgency(models.Model):
    AMENITIES = ("Wi-Fi", "Parking", "Air conditioning", "Shower", "Wheelchair access",
                 "Private entrance", "Waiting area", "Refreshments", "Lift", "Security")
    opening_hours = models.CharField(max_length=280, blank=True)
    amenities = models.JSONField(default=list, blank=True)
    show_calls = models.BooleanField(default=False)
    show_whatsapp = models.BooleanField(default=False)

    BASE_ROSTER_LIMIT = 10

    class Contact(models.TextChoices):
        AGENCY = "agency", "Agency number"
        PERSONAL = "personal", "Individual number"

    default_contact = models.CharField(max_length=8, choices=Contact, default=Contact.AGENCY)
    instructions_requested_at = models.DateTimeField(null=True, blank=True)

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT
    )
    city = models.ForeignKey(City, on_delete=models.PROTECT)
    area = models.ForeignKey(Area, null=True, blank=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=280, blank=True)
    website = models.URLField(blank=True, validators=[URLValidator(schemes=["https"])])
    publication_consent = models.BooleanField(default=False)
    approved = models.BooleanField(default=False)

    class Meta:
        ordering = ["name", "pk"]
        verbose_name_plural = "Massage agencies"
        constraints = [
            models.UniqueConstraint(
                fields=["city", "name"], name="massage_agency_name_city_unique"
            ),
        ]

    @classmethod
    def published(cls):
        from apps.profiles.models import ContentReport
        from apps.subscriptions.models import MembershipPlan, Subscription

        now = timezone.now()
        terms = Subscription.objects.filter(
            owner_id=models.OuterRef("owner_id"),
            country_id=models.OuterRef("city__region__country_id"),
            plan__audience=MembershipPlan.Audience.ORGANISATION,
            status=Subscription.Status.ACTIVE,
            starts_at__lte=now,
            ends_at__gt=now,
        )
        return cls.objects.exclude(pk__in=ContentReport.held_ids("agency_id")).filter(
            approved=True,
            publication_consent=True,
            city__listed_in_directory=True,
            city__region__country__enabled=True,
            city__region__country__listed_in_directory=True,
            owner__is_active=True,
            owner__trashed_at__isnull=True,
            owner__email_verified_at__isnull=False,
            owner__adult_policy_acknowledged_at__isnull=False,
        ).filter(models.Exists(terms))

    def __str__(self):
        return self.name


class AgencyPhoto(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agency = models.ForeignKey(MassageAgency, on_delete=models.CASCADE, related_name="gallery")
    media_digest = models.CharField(max_length=64, null=True, editable=False)
    data = models.BinaryField()
    cover = models.BooleanField(default=False)
    illustrated = models.BooleanField(default=False, editable=False)
    status = models.CharField(max_length=8, choices=[
        ("pending", "Awaiting review"), ("approved", "Approved"), ("rejected", "Rejected"),
    ], default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cover", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["agency"], condition=models.Q(cover=True),
                                    name="one_agency_cover"),
        ]


class AgencyRosterEntry(models.Model):
    class Status(models.TextChoices):
        INVITED = "invited", "Awaiting escort consent"
        REVIEW = "review", "Pending review"
        ACTIVE = "active", "On roster"
        REMOVED = "removed", "Removed"

    agency = models.ForeignKey(
        MassageAgency, related_name="roster", on_delete=models.CASCADE
    )
    profile = models.ForeignKey(
        "profiles.Profile", related_name="agency_roster", on_delete=models.CASCADE,
        null=True, blank=True,
    )
    # A local illustration is never eligible for approval, even by a staff action.
    preview_position = models.PositiveSmallIntegerField(null=True, editable=False)
    display_name = models.CharField(max_length=80, blank=True)
    introduction = models.CharField(max_length=1500, blank=True)
    details = models.JSONField(default=dict, blank=True)
    services = models.ManyToManyField("profiles.ListingService", blank=True)
    contact_source = models.CharField(max_length=8, choices=MassageAgency.Contact, blank=True)
    contact_phone = models.CharField(max_length=24, blank=True)
    permission_at = models.DateTimeField(null=True)
    age_verified = models.BooleanField(default=False)
    identity_verified = models.BooleanField(default=False)
    consent_verified = models.BooleanField(default=False)
    revision = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=8, choices=Status, default=Status.INVITED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(preview_position__isnull=True) & (models.Q(profile__isnull=False) | (
                    ~models.Q(display_name="") & ~models.Q(contact_phone="")
                    & models.Q(contact_source__in=["personal", "agency"], permission_at__isnull=False)
                )) | models.Q(
                    preview_position__range=(0, 10), preview_position__isnull=False,
                    profile__isnull=True, status__in=["review", "removed"],
                    permission_at__isnull=True, age_verified=False, identity_verified=False, consent_verified=False,
                ),
                name="managed_roster_entry_details",
            ),
            models.UniqueConstraint(
                fields=["agency", "preview_position"], name="unique_agency_preview_position",
            ),
            models.UniqueConstraint(
                fields=["agency", "profile"], name="unique_agency_roster_entry"
            ),
            models.UniqueConstraint(
                fields=["profile"],
                condition=models.Q(status="active"),
                name="one_active_agency_per_escort",
            ),
        ]


class AgencyRosterMedia(models.Model):
    class Kind(models.TextChoices):
        MAIN = "main", "Main photo"
        PORTFOLIO = "portfolio", "Gallery photo"
        VIDEO = "video", "Video"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entry = models.ForeignKey(AgencyRosterEntry, on_delete=models.CASCADE, related_name="media")
    replaces = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.RESTRICT, related_name="replacement",
    )
    kind = models.CharField(max_length=10, choices=Kind)
    title = models.CharField(max_length=80, blank=True)
    media_digest = models.CharField(max_length=64, null=True, editable=False)
    data = models.BinaryField()
    consented_at = models.DateTimeField()
    status = models.CharField(max_length=8, choices=Status, default=Status.PENDING)

    class Meta:
        ordering = ["consented_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["entry"], condition=models.Q(kind="main", replaces__isnull=True), name="one_agency_member_main_photo"
            )
        ]


class AgencyCapacityRequest(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        QUOTED = "quoted", "Quote ready"
        ACCEPTED = "accepted", "Awaiting payment"
        PAID = "paid", "Payment confirmed"
        CLOSED = "closed", "Closed"

    draft = models.ForeignKey(
        "accounts.ListingOnboarding", related_name="capacity_requests",
        null=True, blank=True, on_delete=models.CASCADE,
    )
    agency = models.ForeignKey(
        MassageAgency, related_name="capacity_requests",
        null=True, blank=True, on_delete=models.PROTECT,
    )
    requested_limit = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(11)]
    )
    status = models.CharField(max_length=10, choices=Status, default=Status.REQUESTED)
    term = models.ForeignKey(
        "subscriptions.Subscription", on_delete=models.PROTECT, null=True, blank=True
    )
    quoted_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True)
    currency = models.CharField(max_length=3, blank=True)
    payment_reference = models.CharField(
        max_length=120, null=True, blank=True, unique=True
    )
    paid_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(agency__isnull=False, draft__isnull=True)
                    | models.Q(agency__isnull=True, draft__isnull=True, term__isnull=False,
                               status="paid", payment_reference__isnull=False, paid_at__isnull=False)
                    | models.Q(agency__isnull=True, draft__isnull=False, term__isnull=True,
                               status__in=["requested", "quoted", "closed"])
                ),
                name="capacity_request_single_owner",
            ),
            models.UniqueConstraint(
                fields=["draft"],
                condition=models.Q(status__in=["requested", "quoted"]),
                name="one_open_draft_capacity_request",
            ),
            models.UniqueConstraint(
                fields=["agency"],
                condition=models.Q(status__in=["requested", "quoted", "accepted"]),
                name="one_open_agency_capacity_request",
            ),
            models.CheckConstraint(
                condition=models.Q(requested_limit__gt=10),
                name="agency_capacity_above_base",
            ),
        ]


class RosterVerification(models.Model):
    entry = models.OneToOneField(AgencyRosterEntry, on_delete=models.CASCADE, related_name="verification")
    checked_at = models.DateTimeField()
    revision = models.PositiveIntegerField()
