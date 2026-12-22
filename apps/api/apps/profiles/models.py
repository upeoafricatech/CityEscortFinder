import re
import uuid
from datetime import date, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, router, transaction
from django.db.models.functions import MD5, Coalesce, Lower
from django.utils import timezone
from django.utils.text import slugify

from apps.accounts.models import ListingOnboarding
from apps.locations.models import Area
from apps.subscriptions.models import MembershipPlan, Subscription

from .introductions import DEFAULT_TEMPLATE, validate_introduction_template


def default_meeting_preferences():
    return ["incall", "outcall"]


def birthday_cutoff(today: date, years: int) -> date:
    try:
        return today.replace(year=today.year - years)
    except ValueError:
        return today.replace(year=today.year - years, day=28)


class ProfileQuerySet(models.QuerySet):
    def available(self):
        return self.filter(trashed_at__isnull=True, owner__trashed_at__isnull=True)

    def with_public_services(self):
        return self.prefetch_related(
            models.Prefetch(
                "services",
                queryset=ListingService.objects.filter(active=True).only("id", "name"),
                to_attr="active_listing_services",
            ),
            models.Prefetch(
                "nearby_areas", queryset=Area.objects.select_related("parent")
            ),
        )

    def for_directory_cards(self):
        return self.select_related("city__region__country", "area__parent").only(
            "id", "slug", "city__region__country", "city__name", "city__listed_in_directory",
            "city__region__name", "area", "area__parent", "display_name", "introduction",
            "introduction_template", "gender", "show_age", "age_verified_at", "verified_birth_date",
            "created_at", "contact_phone", "share_contact",
        ).with_public_services()

    def active_memberships(self, at):
        return Subscription.objects.filter(
            owner_id=models.OuterRef("owner_id"),
            plan__audience=MembershipPlan.Audience.INDIVIDUAL,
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

    def with_card_photo(self, *, include_pending=False):
        main = ProfilePhoto.objects.filter(
            profile_id=models.OuterRef("pk"),
            kind=ProfilePhoto.Kind.MAIN,
            status__in=(ProfileVideo.Status.APPROVED, ProfileVideo.Status.PENDING)
            if include_pending
            else (ProfileVideo.Status.APPROVED,),
        )
        from .scanning import cleared

        main = cleared(main)
        return self.annotate(card_photo_id=models.Subquery(main.values("pk")[:1]))

    def with_public_card(self):
        from .scanning import cleared

        approved_videos = cleared(ProfileVideo.objects.all()).filter(
            profile_id=models.OuterRef("pk"), status=ProfileVideo.Status.APPROVED
        )
        selected_plan = ListingOnboarding.objects.filter(
            owner_id=models.OuterRef("owner_id"),
            kind=ListingOnboarding.Kind.INDIVIDUAL,
            rate__country_id=models.OuterRef("city__region__country_id"),
            rate__plan__audience=MembershipPlan.Audience.INDIVIDUAL,
            rate__plan__archived=False,
        ).values("rate__plan__directory_tier")
        return self.with_card_photo().annotate(
            has_video=models.Exists(approved_videos),
            badge_tier=models.Case(
                models.When(
                    active_membership=False,
                    publication_payment_override=True,
                    then=Coalesce(
                        models.Subquery(selected_plan[:1]), models.Value("")
                    ),
                ),
                default=models.F("directory_tier"),
            ),
        )

    def ready_for_publication(self, *, allow_inactive=False, at=None):
        at = at or timezone.now()
        earliest = at - timedelta(days=settings.VERIFICATION_VALID_DAYS)
        profiles = self.available().exclude(pk__in=ContentReport.held_ids("profile_id")).filter(
            models.Q(area__isnull=True) | models.Q(area__city_id=models.F("city_id")),
            age_verified_at__gt=earliest, age_verified_at__lte=at,
            identity_verified_at__gt=earliest, identity_verified_at__lte=at,
            owner__email_verified_at__isnull=False,
            owner__adult_policy_acknowledged_at__isnull=False,
            publication_consent=True,
            moderation_status=Profile.Moderation.APPROVED,
            city__region__country__enabled=True,
        ).exclude(display_name="")
        return profiles if allow_inactive else profiles.filter(owner__is_active=True)

    def with_main_photo_review(self):
        main = ProfilePhoto.objects.filter(
            profile_id=models.OuterRef("pk"), kind=ProfilePhoto.Kind.MAIN
        )
        return self.annotate(
            main_photo_status=models.Subquery(main.values("status")[:1])
        )

    def published(self, at=None, tier=None, *, include_paused=False, include_samples=False):
        at = at or timezone.now()
        membership = models.Q(active_membership=True)
        if not tier:
            membership |= models.Q(publication_payment_override=True) & (
                models.Q(publication_override_ends_at__isnull=True)
                | models.Q(publication_override_ends_at__gt=at)
            )
        # A single anti-join allows the database to discard unapproved main photos
        # without selecting and comparing the same scalar subquery twice per row.
        unapproved = ProfilePhoto.objects.filter(
            profile_id=models.OuterRef("pk"), kind=ProfilePhoto.Kind.MAIN,
        ).exclude(status=ProfileVideo.Status.APPROVED)
        profiles = self.ready_for_publication(at=at).with_active_membership(at, tier).filter(
            membership, ~models.Exists(unapproved),
        )
        if include_samples and local_cards_enabled():
            profiles = profiles.with_main_photo_review().filter(
                models.Q(local_sample__isnull=True)
                | models.Q(age_verified_at__isnull=False, identity_verified_at__isnull=False,
                           active_membership=True, main_photo_status="approved")
            )
        else:
            profiles = profiles.filter(local_sample__isnull=True)
        return profiles if include_paused else profiles.filter(paused=False)


class ListingService(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80)
    active = models.BooleanField(default=False)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )

    class Meta:
        ordering = [Lower("name"), "id"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="listing_service_name_unique")
        ]

    def __str__(self):
        return self.name


class IntroductionTemplate(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    text = models.CharField(
        max_length=340,
        default=DEFAULT_TEMPLATE,
        validators=[validate_introduction_template],
        help_text="Use {name}, {town}, {location}, {age_sentence}, {services_sentence} and {nearby_sentence}. Age and services are included only when eligible to display.",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(pk=1), name="single_introduction_template"
            )
        ]

    def __str__(self):
        return "Automatic About message"

    @classmethod
    def current_text(cls):
        return (
            cls.objects.filter(pk=1).values_list("text", flat=True).first()
            or DEFAULT_TEMPLATE
        )


class Profile(models.Model):
    local_sample = models.SlugField(max_length=40, null=True, unique=True, editable=False)

    class Gender(models.TextChoices):
        WOMAN = "woman", "Female"
        MAN = "man", "Male"
        TRANS_WOMAN = "trans_woman", "Trans woman"
        TRANS_MAN = "trans_man", "Trans man"
        NON_BINARY = "non_binary", "Non-binary"
        ANOTHER = "another", "Another identity"
        COUPLE = "couple", "Couple"
        GAY = "gay", "Gay"
        TRANSGENDER = "transgender", "Transsexual (Shemale)"

    class Moderation(models.TextChoices):
        DRAFT = "draft"
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"
        RESTRICTED = "restricted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    trashed_at = models.DateTimeField(null=True, blank=True, db_index=True, editable=False)
    city = models.ForeignKey(
        "locations.City", on_delete=models.PROTECT, null=True, blank=True
    )
    area = models.ForeignKey(
        "locations.Area", on_delete=models.PROTECT, null=True, blank=True
    )
    display_name = models.CharField(max_length=60, blank=True)
    slug = models.SlugField(
        max_length=80,
        allow_unicode=True,
        unique=True,
        null=True,
        blank=True,
        editable=False,
    )
    introduction = models.CharField(max_length=500, blank=True)
    introduction_template = models.CharField(max_length=340, blank=True, editable=False)
    gender = models.CharField(max_length=12, choices=Gender, blank=True)
    contact_phone = models.CharField(max_length=24, blank=True)
    share_contact = models.BooleanField(default=False)
    share_viber = models.BooleanField(default=False)
    contact_email = models.EmailField(blank=True)
    services = models.ManyToManyField(
        ListingService, blank=True, related_name="profiles"
    )
    meeting_preferences = models.JSONField(
        default=default_meeting_preferences, blank=True
    )
    declared_age = models.PositiveSmallIntegerField(null=True, blank=True)
    orientation = models.CharField(max_length=40, blank=True)
    ethnicity = models.CharField(max_length=60, blank=True)
    share_demographics = models.BooleanField(default=False)
    nationality = models.CharField(max_length=60, blank=True)
    body_type = models.CharField(max_length=60, blank=True)
    bust_size = models.CharField(max_length=40, blank=True)
    share_appearance = models.BooleanField(default=False)
    languages = models.JSONField(default=list, blank=True)
    interests = models.JSONField(default=list, blank=True)
    availability = models.JSONField(default=list, blank=True)
    additional_cities = models.ManyToManyField(
        "locations.City", blank=True, related_name="additional_profiles"
    )
    nearby_areas = models.ManyToManyField(
        "locations.Area", blank=True, related_name="nearby_profiles"
    )
    show_age = models.BooleanField(default=False)
    verified_birth_date = models.DateField(
        null=True,
        blank=True,
        help_text="Private. Enter the date established by the adult age verification process.",
    )
    publication_consent = models.BooleanField(default=False)
    publication_preferences_confirmed = models.BooleanField(default=False)
    publication_payment_override = models.BooleanField(default=False, editable=False)
    publication_override_ends_at = models.DateTimeField(null=True, blank=True, editable=False)
    paused = models.BooleanField(default=True)
    age_verified_at = models.DateTimeField(null=True, blank=True)
    identity_verified_at = models.DateTimeField(null=True, blank=True)
    listing_edit = models.JSONField(null=True, editable=False)
    moderation_status = models.CharField(
        max_length=10, choices=Moderation, default=Moderation.DRAFT
    )
    suspended_from_status = models.CharField(
        max_length=10, choices=Moderation, blank=True, editable=False
    )
    suspended_from_paused = models.BooleanField(default=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def public_phone(self):
        digits = self.contact_phone[1:]
        if self.share_contact and self.contact_phone.startswith("+") and digits.isascii() and digits.isdigit():
            return self.contact_phone
        return None

    def __str__(self):
        return self.display_name or f"Profile {self.pk}"

    def save(self, *args, **kwargs):
        fields = kwargs.get("update_fields")
        if (
            self.slug
            or not self.display_name
            or (fields is not None and "display_name" not in fields)
        ):
            return super().save(*args, **kwargs)
        base = slugify(self.display_name, allow_unicode=True) or "profile"
        if re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", base):
            base = f"profile-{base}"
        database = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        if fields is not None:
            kwargs["update_fields"] = {*fields, "slug"}
        matches = type(self).objects.using(database)
        number = 1
        while True:
            self.slug = base if number == 1 else f"{base}-{number}"
            if not matches.filter(slug=self.slug).exists():
                try:
                    with transaction.atomic(using=database):
                        return super().save(*args, **kwargs)
                except IntegrityError:
                    if not matches.filter(slug=self.slug).exists():
                        self.slug = None
                        raise
            number += 1

    def has_publication_override(self, at=None):
        return self.publication_payment_override and (
            not self.publication_override_ends_at
            or self.publication_override_ends_at > (at or timezone.now())
        )

    def publication_blockers(self):
        """Explain the prerequisites shared by staff publication and public reads."""
        blockers = {}
        now = timezone.now()
        earliest = now - timedelta(days=settings.VERIFICATION_VALID_DAYS)
        for key, stamp in (("age", self.age_verified_at), ("identity", self.identity_verified_at)):
            if not stamp or not earliest < stamp <= now:
                blockers[key] = f"Current {key} verification is required."
        if not self.display_name:
            blockers["name"] = "The listing needs a display name."
        if not self.city_id:
            blockers["location"] = "The listing needs a city or town."
        elif self.area_id and self.area.city_id != self.city_id:
            blockers["location"] = (
                "The selected neighbourhood is outside the listing’s city."
            )
        if self.city_id and not self.city.region.country.enabled:
            blockers["market"] = (
                f"The market for {self.city.region.country.name} is closed."
            )
        if not self.owner.email_verified_at:
            blockers["email"] = "The member needs to verify their email address."
        if not self.owner.adult_policy_acknowledged_at:
            blockers["adult_policy"] = "The member needs to accept the adult policy."
        if not self.publication_consent:
            blockers["consent"] = "The member needs to give publication consent."
        if self.moderation_status == self.Moderation.RESTRICTED:
            blockers["review"] = "Unsuspend the profile before publishing."
        elif self.moderation_status != self.Moderation.APPROVED:
            blockers["review"] = "Approve the listing content before publishing."
        return blockers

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

    @property
    def edit_summary(self):
        for key, value in (self.listing_edit or {}).get("changes", {}).items():
            field = self._meta.get_field(key)
            if field.is_relation and value:
                keys = value if field.many_to_many else [value]
                value = ", ".join(str(item) for item in field.related_model.objects.filter(pk__in=keys))
            if isinstance(value, list):
                value = ", ".join(
                    f"{item['name']} ({item['level']})" if isinstance(item, dict) else str(item)
                    for item in value
                )
            yield field.verbose_name, value if value or isinstance(value, bool) else "Cleared"

    def active_service_names(self):
        if hasattr(self, "active_listing_services"):
            return [service.name for service in self.active_listing_services]
        return list(self.services.filter(active=True).values_list("name", flat=True))

    objects = ProfileQuerySet.as_manager()

    class Meta:
        indexes = [models.Index(fields=["moderation_status", "city", "id"])]


class ProfileReview(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="client_reviews")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True)
    rating = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=1000)
    status = models.CharField(max_length=8, choices=Status, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        constraints = [
            models.UniqueConstraint(fields=("profile", "author"), name="one_client_review_per_profile"),
            models.UniqueConstraint(
                "profile", "rating", MD5("comment"),
                condition=models.Q(author__isnull=True),
                name="unique_anonymous_profile_review",
            ),
            models.CheckConstraint(condition=models.Q(rating__range=(1, 5)), name="client_review_rating_range"),
        ]


class ContentReport(models.Model):
    class Reason(models.TextChoices):
        IMPERSONATION = "impersonation"
        WITHDRAW = "withdraw", "Consent withdrawal"
        REMOVAL = "removal", "Urgent removal"
        CONSENT = "consent"
        UNDERAGE = "underage"
        EXPLOITATION = "exploitation"
        OTHER = "other"

    class Status(models.TextChoices):
        NEW = "new", "New"
        REVIEWING = "reviewing", "In review"
        RESOLVED = "resolved", "Resolved"
        DISMISSED = "dismissed", "Dismissed"

    PRIORITY_REASONS = (Reason.UNDERAGE, Reason.EXPLOITATION, Reason.CONSENT, Reason.WITHDRAW, Reason.REMOVAL)
    OPEN_STATUSES = (Status.NEW, Status.REVIEWING)

    profile = models.ForeignKey(Profile, on_delete=models.SET_NULL, null=True)
    agency = models.ForeignKey("locations.MassageAgency", null=True, on_delete=models.SET_NULL)
    person = models.ForeignKey("locations.AgencyRosterEntry", null=True, on_delete=models.SET_NULL)
    media_id = models.UUIDField(null=True, db_index=True)
    scope = models.CharField(max_length=12, default="profile", choices=[
        ("profile", "Profile"), ("agency", "Agency"), ("person", "Agency member"),
        ("media", "Media"), ("request", "Safety request"),
    ])
    held = models.BooleanField(default=False, db_index=True)
    reason = models.CharField(max_length=16, choices=Reason)
    details = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=12, choices=Status, default=Status.NEW)

    @classmethod
    def held_ids(cls, field):
        # A deleted target must never turn a NOT IN subquery into NOT IN (NULL).
        scope = field.removesuffix("_id")
        return cls.objects.filter(held=True, scope=scope).exclude(**{field: None}).values(field)

    @property
    def target_name(self):
        if self.person_id:
            return f"{self.person.display_name} · {self.agency}"
        if self.scope == "request":
            return "Safety request"
        return str(self.agency or self.profile or "Removed listing")

    @property
    def needs_priority(self):
        return (
            self.reason in self.PRIORITY_REASONS and self.status in self.OPEN_STATUSES
        )


class ContentReportDecision(models.Model):
    report = models.ForeignKey(
        ContentReport, on_delete=models.CASCADE, related_name="decisions"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    actor_label = models.CharField(max_length=254)
    action = models.CharField(max_length=12, blank=True)
    from_status = models.CharField(max_length=12, choices=ContentReport.Status)
    to_status = models.CharField(max_length=12, choices=ContentReport.Status)
    note = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-pk",)
        indexes = [models.Index(fields=("report", "-id"), name="report_decision_order")]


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
    media_digest = models.CharField(max_length=64, null=True, editable=False)
    data = models.BinaryField(editable=False)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "-created_at"])]

    @classmethod
    def published(cls):
        from .scanning import cleared

        return cleared(cls.objects.all()).filter(
            status=cls.Status.APPROVED, profile__in=Profile.objects.published()
        )


class ProfilePhoto(models.Model):
    class Kind(models.TextChoices):
        MAIN = "main", "Main photo"
        PORTFOLIO = "portfolio", "Portfolio"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(
        Profile, on_delete=models.CASCADE, related_name="photos"
    )
    kind = models.CharField(max_length=9, choices=Kind)
    status = models.CharField(
        max_length=8, choices=ProfileVideo.Status, default=ProfileVideo.Status.PENDING
    )
    consented_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    media_digest = models.CharField(max_length=64, null=True, editable=False)
    data = models.BinaryField(editable=False)

    class Meta:
        ordering = ["kind", "created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["profile"],
                condition=models.Q(kind="main"),
                name="one_main_profile_photo",
            )
        ]

    @classmethod
    def published(cls):
        from .scanning import cleared

        return cleared(cls.objects.all()).filter(
            status=ProfileVideo.Status.APPROVED, profile__in=Profile.objects.published()
        )


def local_cards_enabled():
    import os

    return settings.DEBUG and os.environ.get("LOCAL_INDIVIDUAL_PREVIEW") == "cards"

class MediaScan(models.Model):
    """The scan is evidence about specific bytes, never publication approval."""
    model_name = models.CharField(max_length=32)
    object_id = models.UUIDField()
    digest = models.CharField(max_length=64, blank=True)
    state = models.CharField(max_length=12, choices=[
        ("waiting", "Quarantined"), ("clean", "Scan passed"), ("blocked", "Blocked"),
        ("error", "Scan unavailable"), ("missing", "Storage error"),
    ], default="waiting")
    scanned_at = models.DateTimeField(null=True)
    signature_date = models.DateTimeField(null=True)
    engine = models.CharField(max_length=120, blank=True)
    retry_at = models.DateTimeField(null=True)
    attempts = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["model_name", "object_id"], name="one_scan_per_file")]
        indexes = [models.Index(fields=["state", "retry_at"], name="scan_retry")]
