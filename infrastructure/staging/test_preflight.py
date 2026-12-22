import os
import shutil
import ssl
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import preflight as gate


def inventory(mode):
    # Syntax fixtures only. No keys, reachable services, database or server startup.
    values = gate.read_env(gate.ROOT / f".env.{mode}.example")
    values.update(
        API_IMAGE="registry.invalid/api@sha256:" + "1" * 64,
        WEB_IMAGE="registry.invalid/web@sha256:" + "2" * 64,
        ADMIN_EMAIL_DOMAINS="company.invalid",
        ADMIN_INVITE_EMAILS="first@company.invalid,second@company.invalid",
        CONSOLE_ALLOWED_CIDR="192.0.2.1/32",
        SECRET_KEY="syntax-only" * 6, POSTGRES_PASSWORD="syntax-only" * 3,
        CONSOLE_MFA_KEY="syntax-only",
        DATABASE_URL="postgresql://directory:" + "syntax-only" * 3 + "@postgres:5432/directory",
    )
    if mode == "staging":
        values["STAGE_DATABASE_URL"] = values["DATABASE_URL"]
    else:
        values.update(SMTP_HOST="smtp.example.org", SMTP_USERNAME="syntax-only",
                      SMTP_PASSWORD="syntax-only", SMTP_FROM_EMAIL="accounts@cityescortfinder.com",
                      SUPPORT_EMAIL="support@cityescortfinder.com")
    return values


class VpsTests(unittest.TestCase):
    @patch("preflight.base64.b64decode", return_value=bytes(32))
    def test_configuration(self, _decode):
        for mode in gate.PROJECTS:
            values = inventory(mode)
            self.assertEqual(gate.validate(values, mode), values["APP_DOMAIN"])
            for key, value in {
                "CONSOLE_ALLOWED_CIDR": "0.0.0.0/0", "SMTP_USE_TLS": "0",
                "ADMIN_INVITE_EMAILS": "one@company.invalid", "API_IMAGE": "app:local",
                "APP_BASE_URL": "http://localhost", "DATABASE_URL": "postgresql://external.invalid",
                "CONSOLE_HOST": values["APP_DOMAIN"], "ALLOW_PUBLIC_INDEXING": "1",
                "SMTP_HOST": "smtp.invalid", "SMTP_PASSWORD": "",
            }.items():
                with self.subTest(mode=mode, key=key), self.assertRaises(gate.Blocked):
                    gate.validate({**values, key: value}, mode)

    @unittest.skipUnless(shutil.which("docker"), "Compose plugin required")
    def test_actual_compose_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "syntax.env"
            for mode in gate.PROJECTS:
                values = inventory(mode)
                if mode == "production":
                    values["SMTP_PASSWORD"] = "'literal-$VALUE#'"
                    values["WEB_PUSH_PRIVATE_KEY"] = r"'syntax line\nsecond line'"
                path.write_text("".join(f"{k}={v}\n" for k, v in values.items()))
                values = gate.read_env(path)
                with patch.dict(os.environ, SMTP_HOST="ignored.invalid", COMPOSE_FILE="ignored.yml"):
                    plan = gate.render(mode, path)
                gate.inspect_plan(plan, mode, values)
                env = plan["services"]["api"]["environment"]
                # Compose escapes literal dollar signs in its reusable config output.
                self.assertEqual(env["SMTP_PASSWORD"].replace("$$", "$"), values["SMTP_PASSWORD"])
                self.assertEqual(env["WEB_PUSH_PRIVATE_KEY"], values.get("WEB_PUSH_PRIVATE_KEY", ""))
                plan["services"]["redis"]["ports"] = [{"target": 6379}]
                with self.assertRaises(gate.Blocked):
                    gate.inspect_plan(plan, mode, values)

    def test_certificate_checks_and_failures(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(ssl.SSLContext, "load_cert_chain") as pair,
            patch("preflight.subprocess.run") as command,
        ):
            folder = Path(tmp).resolve()
            key = folder / "privkey.pem"
            key.touch(mode=0o600)
            if os.name == "nt":
                self.skipTest("Unix permissions required")
            gate.check_tls(folder, ["app.invalid", "staff.invalid"])
            pair.assert_called_once()
            self.assertEqual(command.call_count, 3)
            self.assertIn("staff.invalid", command.call_args.args[0])
            command.side_effect = subprocess.CalledProcessError(1, "openssl")
            with self.assertRaises(subprocess.CalledProcessError):
                gate.check_tls(folder, ["app.invalid"])
            key.chmod(0o644)
            with self.assertRaises(gate.Blocked):
                gate.check_tls(folder, ["app.invalid"])

    def test_invalid_input_redacted(self):
        with (
            patch.object(sys, "argv", ["preflight", "staging", "--env-file", "absent.env"]),
            patch.object(Path, "resolve", side_effect=OSError("sensitive detail")),
            self.assertRaisesRegex(SystemExit, r"^Blocked at private environment file\.") as exc,
        ):
            gate.main()
        self.assertNotIn("sensitive", str(exc.exception))

    def test_probe_uses_loopback_sni_and_checks_the_result(self):
        with (
            patch("preflight.socket.create_connection") as connect,
            patch("preflight.ssl.create_default_context") as tls,
            patch("preflight.http.client.HTTPResponse") as response,
        ):
            result = response.return_value.__enter__.return_value
            result.status = 200
            result.getheader.return_value = "max-age=31536000"
            gate.probe("app.invalid", 8443, "/health/ready", {200})
            connect.assert_called_once_with(("127.0.0.1", 8443), timeout=10)
            self.assertEqual(tls.return_value.wrap_socket.call_args.kwargs["server_hostname"], "app.invalid")
            with self.assertRaises(gate.Blocked):
                gate.probe("app.invalid", 8443, "/admin/", {404})
            result.getheader.return_value = None
            with self.assertRaises(gate.Blocked):
                gate.probe("app.invalid", 8443, "/health/ready", {200})
