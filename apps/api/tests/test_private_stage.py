import os
import runpy
from pathlib import Path
from unittest.mock import patch

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMessage, get_connection

from apps.accounts.management.commands.check_release import configuration


def stage_config(mounted=True, **changes):
    env = dict(
        APP_ENV="production", PRIVATE_STAGING="1",
        APP_BASE_URL="https://staging.directory.test", ALLOWED_HOSTS="staging.directory.test,api",
        CONSOLE_HOST="console.staging.directory.test", SECRET_KEY="syntax-only" * 6,
        DATABASE_URL="postgresql://postgres/directory", REDIS_URL="redis://redis:6379/0",
        SMTP_HOST="mail-disabled.invalid", SMTP_USERNAME="disabled",
        SMTP_PASSWORD="disabled", SMTP_FROM_EMAIL="accounts@staging.invalid",
    )
    with (
        patch.dict(os.environ, {**env, **changes}, clear=True),
        patch("cryptography.fernet.Fernet"),
        patch("os.path.ismount", return_value=mounted),
        patch("os.makedirs") as create,
    ):
        result = runpy.run_path(str(Path(__file__).parents[1] / "config/settings.py"))
        create.assert_called_with("/run/stage-mail/inbox", mode=0o700, exist_ok=True)
        return result


@pytest.mark.parametrize("changes", [
    {"SMTP_HOST": "smtp.directory.test"}, {"SMTP_PASSWORD": "inherited"},
    {"CONSOLE_HOST": "console.directory.test"}, {"PRIVATE_STAGING": "0"},
    {"mounted": False}, {"APP_ENV": "test"},
])
def test_private_stage_requires_isolation(changes):
    with pytest.raises(ImproperlyConfigured):
        stage_config(**changes)


def test_temporary_mail_never_delivers_or_counts_as_production(settings, tmp_path):
    config = stage_config()
    settings.PRIVATE_STAGING = True
    settings.EMAIL_BACKEND = config["EMAIL_BACKEND"]
    settings.EMAIL_FILE_PATH = tmp_path
    settings.EMAIL_HOST = config["EMAIL_HOST"]
    with patch("socket.create_connection", side_effect=AssertionError):
        with get_connection() as backend:
            message = EmailMessage("Private rehearsal", "Test only", to=["staff@directory.invalid"])
            assert backend.send_messages([message]) == 1
    assert b"Private rehearsal" in next(tmp_path.iterdir()).read_bytes()
    assert "outbound-email" in configuration()
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST = "smtp.directory.com"
    settings.EMAIL_HOST_USER = settings.EMAIL_HOST_PASSWORD = "syntax-only"
    settings.EMAIL_USE_TLS = True
    settings.DEFAULT_FROM_EMAIL = "accounts@directory.com"
    assert "outbound-email" in configuration()
    settings.PRIVATE_STAGING = False
    assert "outbound-email" not in configuration()
