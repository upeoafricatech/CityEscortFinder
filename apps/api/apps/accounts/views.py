import logging
from smtplib import SMTPException
from uuid import UUID

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import (
    PasswordResetTokenGenerator,
    default_token_generator,
)
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.profiles.models import Profile
from config.platform_settings import platform_name, sender_address

from .models import ListingOnboarding, User
from .roles import is_member_account

logger = logging.getLogger(__name__)


class VerificationTokenGenerator(PasswordResetTokenGenerator):
    key_salt = "apps.accounts.email-verification"

    def _make_hash_value(self, user, timestamp):
        return (
            f"{user.pk}{user.email}{user.password}{user.email_verified_at}{timestamp}"
        )


verification_tokens = VerificationTokenGenerator()


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class CredentialsSerializer(EmailSerializer):
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=128
    )


def validate_signup_consent(attrs):
    errors = {}
    if not attrs["adult_policy"]:
        errors["adult_policy"] = "Confirm you are at least 18."
    if not attrs["terms_accepted"]:
        errors["terms_accepted"] = "Accept the Terms of Use and Disclaimer to continue."
    if errors:
        raise serializers.ValidationError(errors)


class RegistrationSerializer(CredentialsSerializer):
    display_name = serializers.CharField(max_length=60, write_only=True)

    def validate_display_name(self, value):
        name = " ".join(value.split())
        if "@" in name or "://" in name or not any(c.isalpha() for c in name):
            raise serializers.ValidationError("Choose a public name without an email address or link.")
        return name

    adult_policy = serializers.BooleanField()
    terms_accepted = serializers.BooleanField()

    def validate(self, attrs):
        validate_signup_consent(attrs)
        check_password(attrs["password"], User(email=attrs["email"]))
        return attrs


class TokenSerializer(serializers.Serializer):
    uid = serializers.UUIDField()
    token = serializers.CharField(max_length=128)


class ResetSerializer(TokenSerializer):
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=128
    )


class AccountSerializer(serializers.ModelSerializer):
    profile_in_trash = serializers.SerializerMethodField()
    initials = serializers.SerializerMethodField()

    def get_initials(self, user) -> str:
        from apps.locations.models import MassageAgency

        name = (
            Profile.objects.available().filter(owner=user).values_list("display_name", flat=True).first()
            or MassageAgency.objects.filter(owner=user).values_list("name", flat=True).first()
            or user.get_full_name()
            or user.email.partition("@")[0]
        )
        words = name.split()
        return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()[:2] if words else "?"


    def get_profile_in_trash(self, user) -> bool:
        return Profile.objects.filter(owner=user, trashed_at__isnull=False).exists()

    class Meta:
        model = User
        fields = ["email", "email_verified_at", "profile_in_trash", "initials"]


class SessionSerializer(serializers.Serializer):
    account = AccountSerializer(allow_null=True)
    csrf_token = serializers.CharField()
    google_available = serializers.BooleanField()
    owner_sign_in_required = serializers.BooleanField()


class DetailSerializer(serializers.Serializer):
    detail = serializers.CharField()


def check_password(password, user):
    try:
        validate_password(password, user)
    except ValidationError as error:
        raise serializers.ValidationError({"password": error.messages}) from error


def session_data(request, user=None):
    return {
        "account": AccountSerializer(user).data if user and is_member_account(user) else None,
        "csrf_token": get_token(request),
        "google_available": bool(settings.GOOGLE_CLIENT_ID),
        "owner_sign_in_required": getattr(request, "owner_sign_in_required", False),
    }


def send_account_link(user, *, verification):
    if verification:
        title = "Confirm your email address"
        route = "verify"
        generator = verification_tokens
    else:
        title = "Reset your password"
        route = "reset-password"
        generator = default_token_generator
    link = f"{settings.APP_BASE_URL}/auth/{route}#uid={user.pk}&token={generator.make_token(user)}"
    try:
        send_mail(
            f"{platform_name()} · {title}",
            f"{title} using this link:\n\n{link}\n\nIgnore this email if you did not request it.",
            sender_address(),
            [user.email],
        )
    except (SMTPException, OSError):
        logger.warning(
            "Account email delivery failed", extra={"verification": verification}
        )


@method_decorator(csrf_protect, name="dispatch")
class AccountEndpoint(generics.GenericAPIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def validated(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class Session(AccountEndpoint):
    serializer_class = SessionSerializer
    throttle_scope = None

    def get(self, request):
        return Response(
            session_data(
                request, request.user if request.user.is_authenticated else None
            )
        )


class Register(AccountEndpoint):
    serializer_class = RegistrationSerializer
    throttle_scope = "mail"

    @extend_schema(responses={201: SessionSerializer, 409: DetailSerializer})
    def post(self, request):
        data = self.validated(request)
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    data["email"],
                    data["password"],
                    adult_policy_acknowledged_at=timezone.now(),
                    terms_accepted_at=timezone.now(),
                )
                ListingOnboarding.objects.create(owner=user, preferred_name=data["display_name"])
        except IntegrityError:
            if not User.objects.filter(email__iexact=data["email"]).exists():
                raise
            return Response(
                {
                    "detail": "Account could not be created. Try signing in or resetting your password."
                },
                status=status.HTTP_409_CONFLICT,
            )
        login(request, user)
        send_account_link(user, verification=True)
        return Response(session_data(request, user), status=status.HTTP_201_CREATED)


class Login(AccountEndpoint):
    serializer_class = CredentialsSerializer

    @extend_schema(responses={200: SessionSerializer, 400: DetailSerializer})
    def post(self, request):
        data = self.validated(request)
        user = authenticate(
            request, email=data["email"].lower(), password=data["password"]
        )
        if user is None or not is_member_account(user):
            return Response(
                {"detail": "Email or password is incorrect."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        login(request, user)
        return Response(session_data(request, user))


class Logout(AccountEndpoint):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AccountDeletionSerializer(serializers.Serializer):
    email = serializers.EmailField()


class DeleteAccount(AccountEndpoint):
    permission_classes = [IsAuthenticated]
    serializer_class = AccountDeletionSerializer

    @extend_schema(responses={204: None})
    @transaction.atomic
    def post(self, request):
        data = self.validated(request)
        user = User.objects.select_for_update().get(pk=request.user.pk)
        if not is_member_account(user):
            return Response({"detail": "Account is unavailable."}, status=403)
        if data["email"].casefold() != user.email.casefold():
            raise serializers.ValidationError({"email": "Enter the email address for this account."})
        user.trashed_at = timezone.now()
        user.sessions_revoked_at = user.trashed_at
        user.is_active = False
        user.save(update_fields=["trashed_at", "sessions_revoked_at", "is_active"])
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SendVerification(AccountEndpoint):
    permission_classes = [IsAuthenticated]
    throttle_scope = "mail"

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        if request.user.email_verified_at is None:
            send_account_link(request.user, verification=True)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ForgotPassword(AccountEndpoint):
    serializer_class = EmailSerializer
    throttle_scope = "mail"

    @extend_schema(responses={204: None})
    def post(self, request):
        email = self.validated(request)["email"]
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user and is_member_account(user) and user.has_usable_password():
            send_account_link(user, verification=False)
        return Response(status=status.HTTP_204_NO_CONTENT)


class VerifyEmail(AccountEndpoint):
    serializer_class = TokenSerializer

    @extend_schema(responses={204: None, 400: DetailSerializer})
    @transaction.atomic
    def post(self, request):
        user, token = token_account(self.validated(request))
        if (
            not user
            or user.email_verified_at
            or not verification_tokens.check_token(user, token)
        ):
            return invalid_link()
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResetPassword(AccountEndpoint):
    serializer_class = ResetSerializer

    @extend_schema(responses={204: None, 400: DetailSerializer})
    @transaction.atomic
    def post(self, request):
        data = self.validated(request)
        user, token = token_account(data)
        if not user or not default_token_generator.check_token(user, token):
            return invalid_link()
        check_password(data["password"], user)
        user.set_password(data["password"])
        user.save(update_fields=["password"])
        return Response(status=status.HTTP_204_NO_CONTENT)


def token_account(data: dict) -> tuple[User | None, str]:
    uid: UUID = data["uid"]
    user = User.objects.select_for_update().filter(pk=uid, is_active=True).first()
    return (user if user and is_member_account(user) else None), data["token"]


def invalid_link():
    return Response(
        {"detail": "This link is invalid or expired."},
        status=status.HTTP_400_BAD_REQUEST,
    )
