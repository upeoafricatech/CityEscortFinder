import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower
from django.utils.crypto import salted_hmac


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=email.strip().lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("A superuser must have staff and superuser permissions.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField(unique=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    adult_policy_acknowledged_at = models.DateTimeField(null=True, blank=True)
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    google_subject = models.CharField(
        max_length=255, null=True, blank=True, unique=True
    )
    console_access_granted = models.BooleanField(default=False, editable=False)
    trashed_at = models.DateTimeField(null=True, blank=True, db_index=True, editable=False)
    last_activity_at = models.DateTimeField(null=True, blank=True, editable=False)
    sessions_revoked_at = models.DateTimeField(null=True, blank=True, editable=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    @property
    def signup_method(self):
        # Google registration creates a new subject and never links by matching email.
        if self.google_subject:
            return "google"
        if self.has_usable_password() or self.terms_accepted_at:
            return "email"
        return "unknown"

    def _get_session_auth_hash(self, secret=None):
        if self.sessions_revoked_at is None:
            return super()._get_session_auth_hash(secret=secret)
        return salted_hmac(
            "apps.accounts.session_after_trash",
            f"{self.password}:{self.sessions_revoked_at.isoformat()}",
            secret=secret,
            algorithm="sha256",
        ).hexdigest()

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="account_email_ci_unique")
        ]


class OwnerBootstrap(models.Model):
    claimed_at = models.DateTimeField(null=True)


class ListingOnboarding(models.Model):
    class Kind(models.TextChoices):
        INDIVIDUAL = "individual", "Individual"
        ORGANISATION = "organisation", "Agency"

    owner = models.OneToOneField(User, on_delete=models.CASCADE)
    kind = models.CharField(max_length=12, choices=Kind, default=Kind.INDIVIDUAL)
    step = models.PositiveSmallIntegerField(default=0)
    country = models.ForeignKey(
        "locations.Country", null=True, blank=True, on_delete=models.PROTECT
    )
    agency_contact_phone = models.CharField(max_length=24, blank=True)
    preferred_name = models.CharField(max_length=60, blank=True, editable=False)
    agency_name = models.CharField(max_length=120, blank=True)
    agency_description = models.CharField(max_length=280, blank=True)
    agency_website = models.URLField(blank=True)
    agency_city = models.ForeignKey(
        "locations.City", null=True, blank=True, on_delete=models.SET_NULL
    )
    agency_area = models.ForeignKey(
        "locations.Area", null=True, blank=True, on_delete=models.SET_NULL
    )
    agency_consent = models.BooleanField(default=False)
    rate = models.ForeignKey(
        "subscriptions.MembershipRate", null=True, blank=True, on_delete=models.SET_NULL
    )


def default_uploads_enabled():
    # Preserve local development behavior until the first settings record is saved.
    return settings.APP_ENV == "development"


class PlatformSettings(models.Model):
    individual_photos = models.BooleanField(default=default_uploads_enabled)
    individual_videos = models.BooleanField(default=default_uploads_enabled)
    agency_photos = models.BooleanField(default=default_uploads_enabled)
    agency_videos = models.BooleanField(default=default_uploads_enabled)

    @classmethod
    def upload_policy(cls, *, agency=False):
        prefix = "agency" if agency else "individual"
        values = cls.objects.filter(pk=1).values_list(f"{prefix}_photos", f"{prefix}_videos").first()
        photos, videos = values if values is not None else (default_uploads_enabled(),) * 2
        return {"photo_uploads_enabled": photos, "video_uploads_enabled": videos}

    operator_name = models.CharField(max_length=100, blank=True)
    privacy_email = models.EmailField(blank=True)
    brand_name = models.CharField(max_length=60, blank=True)
    short_name = models.CharField(max_length=16, blank=True)
    tagline = models.CharField(max_length=100, blank=True)
    description = models.CharField(max_length=200, blank=True)
    app_icon = models.BinaryField(default=bytes)
    primary_color = models.CharField(max_length=7, blank=True)
    dark_accent = models.CharField(max_length=7, blank=True)
    support_email = models.EmailField(blank=True)
    logo = models.BinaryField(default=bytes)
    favicon = models.BinaryField(default=bytes)
    verification = models.CharField(max_length=128, blank=True)
    analytics_property = models.CharField(max_length=24, blank=True)
    container = models.CharField(max_length=32, blank=True)
    tracking_enabled = models.BooleanField(default=False)
    whatsapp_phone_id = models.CharField(max_length=32, blank=True)
    sender_name = models.CharField(max_length=60, blank=True)


class LaunchReview(models.Model):
    """An append-only attestation, never a deployment or publication instruction."""

    topic = models.CharField(max_length=40)
    revision = models.PositiveIntegerField()
    confirmed = models.BooleanField()
    context_digest = models.CharField(max_length=64)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["topic", "revision"], name="unique_launch_review_revision")
        ]


class ApprovedStaffEmail(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    approved_at = models.DateTimeField(auto_now_add=True)


class ConsoleAccess(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "Platform administrator"
        MODERATOR = "moderator", "Moderator"
        VERIFIER = "verifier", "Verification officer"
        FINANCE = "finance", "Finance officer"
        SUPPORT = "support", "Customer support"
        CONTENT = "content", "Content manager"
        AUDIT = "audit", "Read-only auditor"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="console")
    role = models.CharField(max_length=16, choices=Role.choices)
    authenticator = models.TextField(blank=True, editable=False)
    last_step = models.BigIntegerField(default=-1, editable=False)
    enrolled_at = models.DateTimeField(null=True, editable=False)
