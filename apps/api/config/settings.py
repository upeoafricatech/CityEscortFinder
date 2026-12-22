import os
from pathlib import Path
from urllib.parse import urlsplit

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parents[1]
APP_ENV = os.environ.get("APP_ENV", "development")
PRIVATE_STAGING = os.environ.get("PRIVATE_STAGING") == "1"
if APP_ENV not in {"development", "test", "production"}:
    raise ImproperlyConfigured("APP_ENV must be development, test, or production.")

PRODUCTION = APP_ENV == "production"
DEBUG = APP_ENV == "development"
MEDIA_SCANNER_HOST = os.environ.get("MEDIA_SCANNER_HOST", "").strip()
MEDIA_SCAN_REQUIRED = PRODUCTION or bool(MEDIA_SCANNER_HOST)
PRIVATE_MEDIA_ROOT = os.environ.get("PRIVATE_MEDIA_ROOT", "/var/lib/directory-media" if PRODUCTION else "")
if PRODUCTION and PRIVATE_MEDIA_ROOT != "/var/lib/directory-media":
    raise ImproperlyConfigured("Mount the private media volume at /var/lib/directory-media.")
PRICING_PREVIEW = os.environ.get("PRICING_PREVIEW") == "1"
PAYMENT_SANDBOX_MODE = os.environ.get("PAYMENT_SANDBOX_MODE", "0") == "1"
DARAJA_LIVE_ENABLED = os.environ.get("DARAJA_LIVE_ENABLED") == "1"
DARAJA_LIVE_CALLBACK_ORIGIN = os.environ.get("DARAJA_LIVE_CALLBACK_ORIGIN", "")
DARAJA_LIVE = {key: os.environ.get("DARAJA_LIVE_" + key.upper(), "").strip()
               for key in ("consumer_key", "consumer_secret", "shortcode", "passkey")}
DARAJA_SANDBOX_KEY = os.environ.get("DARAJA_SANDBOX_KEY", "")
DARAJA_SANDBOX_CALLBACK_ORIGIN = os.environ.get("DARAJA_SANDBOX_CALLBACK_ORIGIN", "")
SECRET_KEY = os.environ.get(
    "SECRET_KEY", "django-insecure-local-only-replace-before-deployment"
)
APP_NAME = os.environ.get("APP_NAME", "CityEscortFinder")
BRAND_PLACEHOLDERS = {
    "short_name": os.environ.get("APP_SHORT_NAME") or "CityEscort",
    "tagline": os.environ.get("APP_TAGLINE") or "Find verified escorts",
    "description": os.environ.get("APP_DESCRIPTION") or (
        f"{'City Escort Finder' if APP_NAME == 'CityEscortFinder' else APP_NAME} helps you find escorts and agencies near you. "
        "Compare profiles, see who’s verified and get in touch directly by phone or WhatsApp."
    ),
    "primary_color": os.environ.get("BRAND_PRIMARY") or "#be185d",
    "dark_accent": os.environ.get("BRAND_ACCENT") or "#f472b6",
}

APP_BASE_URL = os.environ.get("APP_BASE_URL", "http://localhost:3000").rstrip("/")
ADMIN_EMAIL_DOMAINS = frozenset(
    domain.strip().lower()
    for domain in os.environ.get("ADMIN_EMAIL_DOMAINS", "").split(",")
    if domain.strip()
)
DEFAULT_EXCEPTION_REPORTER_FILTER = "config.staff_access.OwnerExceptionReporterFilter"
ADMIN_INVITE_EMAILS = frozenset(
    email.strip().lower() for email in os.environ.get("ADMIN_INVITE_EMAILS", "").split(",") if email.strip()
)
ADMIN_BOOTSTRAP_ENABLED = DEBUG and os.environ.get("ADMIN_BOOTSTRAP_ENABLED") == "1"
ADMIN_BOOTSTRAP_EMAIL = os.environ.get("ADMIN_BOOTSTRAP_EMAIL", "")
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1,api").split(",")
CSRF_TRUSTED_ORIGINS = [
    origin
    for origin in os.environ.get(
        "CSRF_TRUSTED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000" if DEBUG else "",
    ).split(",")
    if origin
]
DATABASE_URL = os.environ.get("DATABASE_URL")
REDIS_URL = os.environ.get("REDIS_URL")
EMAIL_HOST = os.environ.get("SMTP_HOST", "")
EMAIL_PORT = int(os.environ.get("SMTP_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("SMTP_USERNAME", "")
EMAIL_HOST_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("SMTP_USE_TLS", "1") == "1"
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.environ.get("SMTP_FROM_EMAIL", "accounts@example.test")
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_HOST
    else "django.core.mail.backends.console.EmailBackend"
)

if PRODUCTION:
    if (
        len(SECRET_KEY) < 50
        or len(set(SECRET_KEY)) < 5
        or SECRET_KEY.startswith(("django-insecure", "replace"))
    ):
        raise ImproperlyConfigured("Production requires a strong SECRET_KEY.")
    if not DATABASE_URL or not DATABASE_URL.startswith(
        ("postgres://", "postgresql://")
    ):
        raise ImproperlyConfigured("Production requires a PostgreSQL DATABASE_URL.")
    if not REDIS_URL or not EMAIL_HOST or not EMAIL_USE_TLS:
        raise ImproperlyConfigured("Production requires Redis and SMTP with TLS.")
    if (
        "@" not in DEFAULT_FROM_EMAIL
        or DEFAULT_FROM_EMAIL.endswith(".test")
        or not EMAIL_HOST_USER
        or not EMAIL_HOST_PASSWORD
    ):
        raise ImproperlyConfigured(
            "Production requires a sender and authenticated SMTP."
        )
    origin = urlsplit(APP_BASE_URL)
    if (
        origin.scheme != "https"
        or not origin.hostname
        or origin.hostname not in ALLOWED_HOSTS
        or "*" in ALLOWED_HOSTS
        or origin.path
        or origin.query
        or origin.fragment
        or origin.username
    ):
        raise ImproperlyConfigured("Production requires an allowed HTTPS APP_BASE_URL.")
    if os.environ.get("PAYMENT_SANDBOX_MODE", "0") != "0":
        raise ImproperlyConfigured("Sandbox payments are unavailable in production.")

INSTALLED_APPS = [
    "config.admin.OwnerAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "apps.accounts",
    "apps.locations",
    "apps.subscriptions",
    "apps.profiles",
    "apps.announcements",
    "apps.activity",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.middleware.console_host",
    "config.middleware.api_response_headers",
    "config.middleware.WorkspaceSessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "config.middleware.member_session_boundary",
    "apps.activity.context.activity_middleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "config.console_roles.ConsolePolicy",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
AUTH_USER_MODEL = "accounts.User"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "en"
TIME_ZONE = "Africa/Nairobi"
WEB_PUSH_PRIVATE_KEY = os.environ.get("WEB_PUSH_PRIVATE_KEY", "").replace("\\n", "\n")
WEB_PUSH_CONTACT = os.environ.get("WEB_PUSH_CONTACT", "")
USE_TZ = True
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "config" / "static"]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "DIRS": [BASE_DIR / "config" / "templates"],
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {
    "default": (
        dj_database_url.parse(DATABASE_URL, conn_max_age=60, conn_health_checks=True)
        if DATABASE_URL
        else {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}
    )
}
CACHES = {
    "default": (
        {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
        if REDIS_URL
        else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    )
}
CELERY_BROKER_URL = REDIS_URL or "redis://localhost:6379/0"
CELERY_TASK_IGNORE_RESULT = True
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_BEAT_SCHEDULE = {
    "purge-expired-trash": {
        "task": "apps.profiles.tasks.purge_expired_trash",
        "schedule": 3600,
    },
    "remind-expiring-listings": {
        "task": "apps.subscriptions.tasks.remind_expiring_listings",
        "schedule": 60,
    },
    "expire-memberships": {
        "task": "apps.subscriptions.tasks.expire_memberships",
        "schedule": 300,
    },
}

if MEDIA_SCAN_REQUIRED:
    CELERY_BEAT_SCHEDULE["scan-media"] = {"task": "apps.profiles.tasks.scan_media", "schedule": 30}

CELERY_BEAT_SCHEDULE["dispatch-reminders"] = {"task": "apps.subscriptions.push.dispatch", "schedule": 60}

if (PAYMENT_SANDBOX_MODE and not PRODUCTION) or (PRODUCTION and DARAJA_LIVE_ENABLED):
    CELERY_BEAT_SCHEDULE["check-daraja-sandbox-payments"] = {
        "task": "apps.subscriptions.tasks.check_daraja_sandbox_payments",
        "schedule": 20,
    }


PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{validator}"}
    for validator in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]
SESSION_COOKIE_SECURE = PRODUCTION
OWNER_SESSION_COOKIE_NAME = "owner_sessionid"
OWNER_CSRF_COOKIE_NAME = "owner_csrftoken"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = PRODUCTION
CSRF_COOKIE_HTTPONLY = True
CSRF_FAILURE_VIEW = "config.middleware.csrf_failure"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if PRODUCTION else None
SECURE_HSTS_SECONDS = 31536000 if PRODUCTION else 0
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
DATA_UPLOAD_MAX_MEMORY_SIZE = 128 * 1024

# Per account and shared network, per UTC hour. File count and size caps remain separate.
UPLOAD_LIMITS = {"photo": (150, 600), "video": (40, 160)}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication"
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": ["config.throttling.IpScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "auth": "15/minute",
        "mail": "5/minute",
        "report": "10/hour",
        "profile_review": "10/hour",
        "location_addition": "10/hour",
        "listing_service": "60/hour",
    },
    # The production proxy overwrites this header with exactly one trusted hop.
    "NUM_PROXIES": 1 if PRODUCTION else 0,
}
SPECTACULAR_SETTINGS = {
    "TITLE": APP_NAME,
    "DESCRIPTION": "Directory API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "ENUM_NAME_OVERRIDES": {"DirectoryTierEnum": "apps.subscriptions.models.MembershipPlan.DirectoryTier"},
}

WHATSAPP_ACCESS_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN", "")
GA_REPORT_ACCESS_TOKEN = os.environ.get("GA_REPORT_ACCESS_TOKEN", "")


VERIFICATION_VALID_DAYS = int(os.environ.get("VERIFICATION_VALID_DAYS", "365"))
if not 1 <= VERIFICATION_VALID_DAYS <= 3650:
    raise ImproperlyConfigured("Set a verification term between 1 and 3650 days.")

CONSOLE_HOST = os.environ.get("CONSOLE_HOST", "").strip().lower() if PRODUCTION else ""
CONSOLE_ENABLED = DEBUG or bool(CONSOLE_HOST)
CONSOLE_MFA = PRODUCTION or os.environ.get("CONSOLE_MFA") == "1"
CONSOLE_MFA_KEY = os.environ.get("CONSOLE_MFA_KEY", "")
STATIC_ROOT = BASE_DIR / "staticfiles"
if CONSOLE_HOST:
    import re

    if (not re.fullmatch(r"[a-z0-9][a-z0-9.-]+[a-z0-9]", CONSOLE_HOST)
            or CONSOLE_HOST == urlsplit(APP_BASE_URL).hostname):
        raise ImproperlyConfigured("Use a separate console hostname.")
    ALLOWED_HOSTS.append(CONSOLE_HOST)
if CONSOLE_ENABLED and CONSOLE_MFA:
    from cryptography.fernet import Fernet

    try:
        Fernet(CONSOLE_MFA_KEY)
    except (ValueError, TypeError):
        raise ImproperlyConfigured("Configure a dedicated Fernet CONSOLE_MFA_KEY.") from None
    if not EMAIL_HOST:
        raise ImproperlyConfigured("Authenticator enrollment requires SMTP.")

if PRODUCTION and urlsplit(APP_BASE_URL).hostname.startswith("staging.") and not PRIVATE_STAGING:
    raise ImproperlyConfigured("Staging origins require the private overlay.")

if PRIVATE_STAGING:
    if (
        not PRODUCTION or not CONSOLE_HOST
        or not urlsplit(APP_BASE_URL).hostname.startswith("staging.")
        or CONSOLE_HOST != "console." + urlsplit(APP_BASE_URL).hostname
        or EMAIL_HOST != "mail-disabled.invalid"
        or (EMAIL_HOST_USER, EMAIL_HOST_PASSWORD) != ("disabled", "disabled")
        or DEFAULT_FROM_EMAIL != "accounts@staging.invalid"
        or not os.path.ismount("/run/stage-mail")
    ):
        raise ImproperlyConfigured("Private staging requires isolated hosts and a temporary mailbox.")
    EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
    EMAIL_FILE_PATH = "/run/stage-mail/inbox"
    os.makedirs(EMAIL_FILE_PATH, mode=0o700, exist_ok=True)
