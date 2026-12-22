"""Operations status contains fixed issue codes only."""
import http.client
import json
import shutil
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from cryptography import x509
from snapshot import COMPOSE, MEDIA, PROBE, execute, inside
from vault import manifest, snapshots

INTERVAL = 6 * 3600
STALE = INTERVAL + 3600


def age(root, key):
    generation = snapshots(root)
    if not generation:
        return float("inf")
    latest = generation[0]
    manifest(key, latest)
    return time.time() - int(latest.name.split("-")[1])


def services():
    rows = execute(*COMPOSE, "ps", "-a", "--format", "json").splitlines()
    running = {r["Service"] for r in map(json.loads, rows)
               if r["State"] == "running" and r["Health"] in ("healthy", "")}
    return sorted({"api", "web", "worker", "scheduler", "redis", "postgres", "nginx"} - running)


def capacity():
    for service, path in [("postgres", "/var/lib/postgresql/data"), ("api", MEDIA), ("redis", "/data")]:
        line = execute(*inside(service, "df", "-Pk", path)).splitlines()[-1].split()
        if int(line[3]) < 1024**2 or int(line[4].strip("%")) >= 90:
            return ["disk-"+service]
    return []


def certificate():
    if execute(*inside("api", "printenv", "APP_ENV")) != "production":
        return []
    pem = execute(*inside("nginx", "cat", "/etc/nginx/tls/fullchain.pem"))
    cert = x509.load_pem_x509_certificates(pem.encode())[0]
    now = datetime.now(UTC)
    if cert.not_valid_before_utc > now or cert.not_valid_after_utc <= now + timedelta(days=21):
        return ["tls-expiry"]
    return []


def check(root, key):
    issues = []
    checks = {
        "backup": lambda: [] if 0 <= age(root, key) < STALE else ["backup-stale"],
        "backup-disk": lambda: ["backup-disk"] if shutil.disk_usage(root).free < 2**30 else [],
        "services": services, "capacity": capacity, "certificate": certificate,
        "database": lambda: [] if execute(*inside("postgres", "psql", "-U", "directory",
                      "-Atc", "select 1")) == "1" else ["database"],
        "scheduler-heartbeat": lambda: execute(*inside("scheduler", "python", "-c", PROBE, "scheduler")) or [],
        "queue": lambda: ["queue-backlog"] if int(execute(*inside("redis", "redis-cli", "llen", "celery"))) > 100 else [],
        "payments-delivery": lambda: json.loads(execute(*inside("api", "python", "-c", PROBE, "monitor"))),
    }
    for label, probe in checks.items():
        try:
            issues.extend(probe())
        except Exception:  # noqa: BLE001 - keep other probes running and redact details
            issues.append(label+"-unavailable")
    return sorted(set(issues))


def publish_status(issues, seconds):
    """Send only an age and fixed categories to the local API process after heartbeat acceptance."""
    categories = set()
    if any(item.startswith("backup") for item in issues) or not 0 <= seconds < STALE:
        categories.add("backup-attention")
    if set(issues) & {"scanner-unavailable", "media-quarantine", "scan-backlog"}:
        categories.add("scan-attention")
    if "push-delivery" in issues:
        categories.add("delivery-attention")
    if any(not item.startswith("backup") and item not in {
        "scanner-unavailable", "media-quarantine", "scan-backlog", "push-delivery"
    } for item in issues):
        categories.add("monitor-attention")
    status = {"at": int(time.time()), "issues": sorted(categories),
              "age": int(seconds) if 0 <= seconds < float("inf") else None}
    execute(*inside("api", "python", "-c", PROBE, "publish", json.dumps(status)))


def report(issues, endpoint=None):
    body = json.dumps({"service": "directory-recovery", "time": int(time.time()),
                       "issues": sorted(set(issues))})
    print(body, flush=True)
    if endpoint:
        url = urlsplit(endpoint)
        if url.scheme != "https" or not url.hostname or url.username or url.password or url.fragment:
            raise ValueError("Invalid monitoring endpoint")
        connection = http.client.HTTPSConnection(url.hostname, url.port, timeout=10)
        try:
            connection.request("POST", (url.path or "/") + ("?"+url.query if url.query else ""),
                               body, {"Content-Type": "application/json"})
            if not 200 <= connection.getresponse().status < 300:
                raise RuntimeError("Alert rejected")
        finally:
            connection.close()
