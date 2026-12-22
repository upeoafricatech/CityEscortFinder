"""Read-only VPS checks. Never start services, publish DNS or deliver a message."""
import argparse
import base64
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
APP_SERVICES = ("api", "migrate", "worker", "scheduler")
STAGE_MAIL = {
    "SMTP_HOST": "mail-disabled.invalid", "SMTP_USERNAME": "disabled",
    "SMTP_PASSWORD": "disabled", "SMTP_FROM_EMAIL": "accounts@staging.invalid",
}
PROJECTS = {"staging": "cef-private-stage", "production": "cef-production"}


class Blocked(Exception):
    """Only fixed, non-sensitive labels may be emitted."""


def require(ok, label):
    if not ok:
        raise Blocked(label)


def read_env(path):
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        require(sep and re.fullmatch("[A-Z][A-Z0-9_]*", key) and key not in values
                and not key.startswith(("COMPOSE_", "DOCKER_")), "environment file format")
        if re.fullmatch(r"'[^']*'", value):
            value = value[1:-1]
        else:
            require(not re.search(r"""[\s$'"#\\]""", value), "use literal single-line values")
        values[key] = value
    return values


def validate(values, mode):
    stage = mode == "staging"
    domain = ("staging." if stage else "") + "cityescortfinder.com"
    expected = {
        "APP_ENV": "production", "APP_DOMAIN": domain, "APP_BASE_URL": "https://" + domain,
        "CONSOLE_HOST": "console." + domain, "ALLOWED_HOSTS": domain + ",api",
        "CSRF_TRUSTED_ORIGINS": "", "ALLOW_PUBLIC_INDEXING": "0", "PAYMENT_SANDBOX_MODE": "0",
        "REDIS_URL": "redis://redis:6379/0", "SMTP_USE_TLS": "1", "SMTP_PORT": "587",
        "TLS_DIR": f"/etc/cef/{mode}/tls",
    }
    if stage:
        expected.update(STAGE_MAIL, STAGE_TLS_DIR=expected["TLS_DIR"], STAGE_DATABASE_URL=values["DATABASE_URL"])
    for key, value in expected.items():
        require(values.get(key) == value, key)
    for key in ("API_IMAGE", "WEB_IMAGE"):
        require(re.fullmatch(r"[\w./:-]+@sha256:[0-9a-f]{64}", values[key]), key)
    require(values["API_IMAGE"] != values["WEB_IMAGE"], "distinct app images")
    subnet = ipaddress.ip_network(values["CONSOLE_ALLOWED_CIDR"])
    ip = subnet.network_address
    require(subnet.version == 4 and subnet.prefixlen == 32 and "/" in values["CONSOLE_ALLOWED_CIDR"]
            and not (ip.is_multicast or ip.is_unspecified or ip.is_loopback or ip.is_reserved or ip.is_link_local),
            "one restricted console source IPv4 /32")
    secret, password, factor = (values[k] for k in ("SECRET_KEY", "POSTGRES_PASSWORD", "CONSOLE_MFA_KEY"))
    require(len(secret) >= 50 and len(set(secret)) >= 5
            and not secret.startswith(("django-insecure", "replace")), "Django secret")
    require(len(base64.b64decode(factor, altchars=b"-_", validate=True)) == 32
            and len({secret, password, factor}) == 3, "separate MFA key")
    db = urlsplit(values["DATABASE_URL"])
    require(db.scheme == "postgresql" and db.hostname == "postgres" and db.port == 5432
            and db.username == "directory" and db.path == "/directory"
            and not db.query and not db.fragment and len(password) >= 24
            and unquote(db.password or "") == password, "dedicated internal PostgreSQL")
    domains = set(values["ADMIN_EMAIL_DOMAINS"].lower().split(","))
    staff = set(values["ADMIN_INVITE_EMAILS"].lower().split(","))
    require(len(staff) >= 2 and all(re.fullmatch(r"[\w.+-]+@[\w.-]+\.[a-z]+", email)
            and email.split("@")[1] in domains for email in staff), "two approved work addresses")
    if not stage:
        host = values["SMTP_HOST"].lower()
        require(re.fullmatch(r"[a-z0-9.-]+\.[a-z]+", host)
                and not host.endswith((".invalid", ".test", ".local", ".example"))
                and all(values[k] and values[k] != "disabled" for k in ("SMTP_USERNAME", "SMTP_PASSWORD"))
                and re.fullmatch(r"[\w.+-]+@cityescortfinder\.com", values["SMTP_FROM_EMAIL"])
                and re.fullmatch(r"[\w.+-]+@cityescortfinder\.com", values["SUPPORT_EMAIL"]),
                "authenticated SMTP, sender and support")
    return domain


def render(mode, path):
    files = ["compose.yml", "compose.prod.yml", "compose.scan.yml", "compose.vps.yml"]
    if mode == "staging":
        files.append("compose.private.yml")
    args = ["docker", "compose", "--env-file", str(path), "-p", PROJECTS[mode], "--profile", "operations"]
    for name in files:
        args.extend(["-f", name])
    env = {k: os.environ[k] for k in ("PATH", "HOME", "USERPROFILE", "SystemRoot", "TEMP", "TMP",
                                     "ProgramFiles", "ProgramData", "LOCALAPPDATA", "APPDATA", "PATHEXT")
           if k in os.environ}
    result = subprocess.run([*args, "config", "--format", "json"], cwd=ROOT, env=env, timeout=30,
                            capture_output=True, check=True)
    return json.loads(result.stdout)


def inspect_plan(plan, mode, values):
    stage = mode == "staging"
    prefix = PROJECTS[mode]
    require(plan["name"] == prefix, "project")
    for volume in plan["volumes"].values():
        require(not volume.get("external") and volume["name"].startswith(prefix + "_"), "volume isolation")
    services = plan["services"]
    require(set(services) == {*APP_SERVICES, "web", "postgres", "redis", "nginx", "signatures", "clamav"},
            "unexpected services")
    for name, service in services.items():
        require(not service.get("build") and not service.get("network_mode"), "unexpected build or host network")
        for mount in service.get("volumes", []):
            if mount["type"] == "bind":
                require(name in ("nginx", "signatures", "clamav") and mount.get("read_only")
                        and (mount["source"] == values["TLS_DIR"] or
                             Path(mount["source"]).resolve().is_relative_to(ROOT / "infrastructure")),
                        "unexpected host mount")
        if name != "nginx":
            require(not service.get("ports"), "private service exposed")
            if stage:
                require(all(plan["networks"][net].get("internal") for net in service["networks"]),
                        "private egress")
    edge = services["nginx"]
    ports = [(p.get("host_ip"), str(p["published"]), p["target"]) for p in edge["ports"]]
    if stage:
        require(ports == [("127.0.0.1", "8443", 443)], "private HTTPS binding")
    else:
        require(sorted(ports) == [(None, "443", 443), (None, "80", 80)], "production bindings")
    require(any(m["target"] == "/etc/nginx/tls" and m["source"] == values["TLS_DIR"]
                for m in edge["volumes"]), "TLS mount")
    for key in ("APP_DOMAIN", "CONSOLE_HOST", "CONSOLE_ALLOWED_CIDR"):
        require(edge["environment"][key] == values[key], "edge configuration")
    for name in APP_SERVICES:
        service = services[name]
        env = service["environment"]
        require(service["image"] == values["API_IMAGE"] and env["MEDIA_SCANNER_HOST"] == "clamav"
                and env["ADMIN_BOOTSTRAP_ENABLED"] == "0" and env["DARAJA_LIVE_ENABLED"] in ("", "0")
                and env["DATABASE_URL"] == values["DATABASE_URL"]
                and (env.get("PRIVATE_STAGING") == "1") == stage, "application configuration")
        if stage:
            require(all(env[k] == v for k, v in STAGE_MAIL.items())
                    and any("/run/stage-mail:" in opt for opt in service.get("tmpfs", []))
                    and not any(env[k] for k in env if k.startswith(
                        ("WEB_PUSH_", "GOOGLE_", "DARAJA_SANDBOX_", "GA_REPORT_", "WHATSAPP_"))),
                    "private provider isolation")
    require(services["web"]["image"] == values["WEB_IMAGE"]
            and services["web"]["environment"]["ALLOW_PUBLIC_INDEXING"] == "0", "web configuration")


def check_tls(directory, hosts):
    cert, key = directory / "fullchain.pem", directory / "privkey.pem"
    require(key.stat().st_mode & 0o077 == 0 and all(
        f.resolve().parent == directory for f in (cert, key)), "key permissions or TLS path")
    ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(cert, key, password=b"")
    commands = [["x509", "-in", cert, "-noout", "-checkend", str(14 * 86400)]]
    for host in hosts:
        commands.append(["verify", "-purpose", "sslserver", "-verify_hostname", host, "-untrusted", cert, cert])
    for command in commands:
        subprocess.run(["openssl", *command], capture_output=True, timeout=10, check=True)


def probe(host, port, path, expected):
    # Connect only to the local edge. Supply the real SNI and verify against system trust.
    with (
        socket.create_connection(("127.0.0.1", port), timeout=10) as raw,
        ssl.create_default_context().wrap_socket(raw, server_hostname=host) as sock,
    ):
        sock.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n".encode())
        with http.client.HTTPResponse(sock) as response:
            response.begin()
            require(response.status in expected and response.getheader("Strict-Transport-Security"),
                    "local HTTPS response")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=PROJECTS)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--probe", action="store_true", help="also verify an already running local HTTPS edge")
    args = parser.parse_args()
    step = "private environment file"
    try:
        path = args.env_file.resolve(strict=True)
        require(not path.is_relative_to(ROOT) and path.stat().st_mode & 0o077 == 0, step)
        values = read_env(path)
        inventory = read_env(ROOT / f".env.{args.mode}.example")
        require(values.keys() <= inventory.keys(), "unexpected environment variables")
        require(not any(values.get(k) for k in values if k.startswith("STORAGE_") or k == "PAYMENT_PROVIDER"),
                "unsupported external storage or payment selector")
        step = "application, staff and email settings"
        domain = validate(values, args.mode)
        staff = values["CONSOLE_HOST"]
        step = "isolated Compose plan"
        inspect_plan(render(args.mode, path), args.mode, values)
        step = "certificate chain, validity and key"
        check_tls(Path(values["TLS_DIR"]), [domain, staff])
        if args.probe:
            step = "loopback HTTPS probe"
            port = 8443 if args.mode == "staging" else 443
            probe(domain, port, "/health/ready", {200})
            probe(domain, port, "/admin/", {404})
            probe(staff, port, "/admin/login/", {200, 403})
    except Blocked as exc:
        raise SystemExit(f"Blocked at {exc}.") from None
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError, http.client.HTTPException):
        raise SystemExit(f"Blocked at {step}. Check inputs and tools privately.") from None
    print("VPS configuration checks passed. External access, delivery and release approval remain separate.")


if __name__ == "__main__":
    main()
