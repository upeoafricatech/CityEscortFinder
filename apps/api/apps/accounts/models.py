import uuid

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
