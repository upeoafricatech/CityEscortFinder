import uuid
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.subscriptions.models import Subscription


def birthday_cutoff(today: date, years: int) -> date:
    try:
        return today.replace(year=today.year - years)
    except ValueError:
        return today.replace(year=today.year - years, day=28)


class ProfileQuerySet(models.QuerySet):
    def active_memberships(self, at):
        return Subscription.objects.filter(
            owner_id=models.OuterRef("owner_id"),
            country_id=models.OuterRef("city__region__country_id"),
            status=Subscription.Status.ACTIVE,
            starts_at__lte=at,
            ends_at__gt=at,
        )

    def with_active_membership(self, at=None, tier=None):
        membership = self.active_memberships(at or timezone.now())
        if tier:
            membership = membership.filter(plan__directory_tier=tier)
        return self.annotate(active_membership=models.Exists(membership))

    def with_directory_tier(self, at=None):
        membership = self.active_memberships(at or timezone.now())
        return self.annotate(
            directory_tier=models.Case(
                models.When(
                    models.Exists(membership.filter(plan__directory_tier="vvip")),
                    then=models.Value("vvip"),
                ),
                models.When(
                    models.Exists(membership.filter(plan__directory_tier="vip")),
                    then=models.Value("vip"),
                ),
                default=models.Value(""),
            )
        )

    def published(self, at=None, tier=None):
        at = at or timezone.now()
        return (
            self.with_active_membership(at, tier)
            .filter(
                models.Q(area__isnull=True)
                | models.Q(area__city_id=models.F("city_id")),
                active_membership=True,
                owner__is_active=True,
                owner__email_verified_at__isnull=False,
                owner__adult_policy_acknowledged_at__isnull=False,
                age_verified_at__isnull=False,
                age_verified_at__lte=at,
                identity_verified_at__isnull=False,
                identity_verified_at__lte=at,
                publication_consent=True,
                paused=False,
                moderation_status=Profile.Moderation.APPROVED,
                city__region__country__enabled=True,
            )
            .exclude(display_name="")
        )


class Profile(models.Model):
    class Gender(models.TextChoices):
        WOMAN = "woman", "Woman"
        MAN = "man", "Man"
        TRANS_WOMAN = "trans_woman", "Trans woman"
        TRANS_MAN = "trans_man", "Trans man"
        NON_BINARY = "non_binary", "Non-binary"
        ANOTHER = "another", "Another identity"

    class Moderation(models.TextChoices):
        DRAFT = "draft"
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"
        RESTRICTED = "restricted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    city = models.ForeignKey(
        "locations.City", on_delete=models.PROTECT, null=True, blank=True
    )
    area = models.ForeignKey(
        "locations.Area", on_delete=models.PROTECT, null=True, blank=True
    )
    display_name = models.CharField(max_length=60, blank=True)
    introduction = models.CharField(max_length=500, blank=True)
    gender = models.CharField(max_length=12, choices=Gender, blank=True)
    show_age = models.BooleanField(default=False)
    verified_birth_date = models.DateField(
        null=True,
        blank=True,
        help_text="Private. Enter the date established by the adult age verification process.",
    )
    publication_consent = models.BooleanField(default=False)
    paused = models.BooleanField(default=True)
    age_verified_at = models.DateTimeField(null=True, blank=True)
    identity_verified_at = models.DateTimeField(null=True, blank=True)
    moderation_status = models.CharField(
        max_length=10, choices=Moderation, default=Moderation.DRAFT
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()
        if self.verified_birth_date:
            today = timezone.localdate()
            if (
                not self.age_verified_at
                or self.age_verified_at > timezone.now()
                or not birthday_cutoff(today, 121)
                < self.verified_birth_date
                <= birthday_cutoff(today, 18)
            ):
                raise ValidationError(
                    {
                        "verified_birth_date": "Enter a verified adult birth date for an age between 18 and 120."
                    }
                )

    @property
    def public_age(self) -> int | None:
        if not (self.show_age and self.age_verified_at and self.verified_birth_date):
            return None
        today = timezone.localdate()
        birth = self.verified_birth_date
        age = (
            today.year
            - birth.year
            - ((today.month, today.day) < (birth.month, birth.day))
        )
        return age if 18 <= age <= 120 else None

    objects = ProfileQuerySet.as_manager()

    class Meta:
        indexes = [models.Index(fields=["moderation_status", "city", "id"])]


class ContentReport(models.Model):
    class Reason(models.TextChoices):
        IMPERSONATION = "impersonation"
        CONSENT = "consent"
        UNDERAGE = "underage"
        EXPLOITATION = "exploitation"
        OTHER = "other"

    profile = models.ForeignKey(Profile, on_delete=models.SET_NULL, null=True)
    reason = models.CharField(max_length=16, choices=Reason)
    details = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ProfileVideo(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(
        Profile, on_delete=models.CASCADE, related_name="videos"
    )
    title = models.CharField(max_length=80)
    status = models.CharField(max_length=8, choices=Status, default=Status.PENDING)
    consented_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    data = models.BinaryField(editable=False)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "-created_at"])]

    @classmethod
    def published(cls):
        return cls.objects.filter(
            status=cls.Status.APPROVED, profile__in=Profile.objects.published()
        )
