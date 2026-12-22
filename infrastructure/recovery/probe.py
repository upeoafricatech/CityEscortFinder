"""Runs inside the API image on the source or a network-isolated restore."""
import hashlib
import json
import os
import sys
import time
from datetime import timedelta
from pathlib import Path

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()


def media():
    root = Path(os.environ["PRIVATE_MEDIA_ROOT"])
    if not root.is_dir():
        raise RuntimeError("missing media root")
    digest = hashlib.sha256()
    count = 0
    for p in sorted(root.rglob("*")):
        if p.is_symlink() or not (p.is_file() or p.is_dir()):
            raise RuntimeError("unexpected storage entry")
        if p.is_file():
            with p.open("rb") as stream:
                digest.update(os.fsencode(p.relative_to(root)) + b"\0")
                digest.update(hashlib.file_digest(stream, "sha256").digest())
            count += 1
    return [count, digest.hexdigest()]


def fingerprint():
    from django.db import connection, transaction
    from psycopg import sql

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        cursor.execute("SET LOCAL TIME ZONE 'UTC'")
        cursor.execute("SELECT current_database(), pg_export_snapshot()")
        db, snapshot = cursor.fetchone()
        if db != "directory":
            raise RuntimeError("unexpected database")
        if sys.argv[1] == "source":
            print(snapshot, flush=True)
            if sys.stdin.readline().strip() != "dumped":
                return
        cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")
        tables = {}
        for (name,) in cursor.fetchall():
            digest = hashlib.sha256()
            count = 0
            query = sql.SQL("SELECT sha256(convert_to(row_to_json(t)::text,'UTF8')) FROM public.{} t ORDER BY 1")
            with connection.connection.cursor(name="fingerprint") as rows:
                rows.execute(query.format(sql.Identifier(name)))
                for (value,) in rows:
                    digest.update(value)
                    count += 1
            tables[name] = [count, digest.hexdigest()]
        if not {"accounts_user", "subscriptions_membershipreceipt", "profiles_profile"} <= tables.keys():
            raise RuntimeError("missing app tables")
        cursor.execute("""SELECT count(*) FROM subscriptions_membershipreceipt r
             LEFT JOIN subscriptions_subscription s ON r.subscription_id = s.id
             WHERE s.id IS NULL""")
        if cursor.fetchone()[0]:
            raise RuntimeError("missing subscription")
        return tables


def monitor():
    from apps.subscriptions.models import PaymentNotice
    from apps.subscriptions.readiness import payment_health
    from django.conf import settings
    from django.utils import timezone

    now = timezone.now()
    health = payment_health()
    issues = []
    if sys.argv[1] == "monitor":
        from apps.accounts.release import safety_issues
        issues.extend(safety_issues())
    if getattr(settings, "MEDIA_SCAN_REQUIRED", False):
        from apps.profiles.models import MediaScan
        from apps.profiles.scanning import ScannerUnavailable, version
        try:
            version()
        except ScannerUnavailable:
            issues.append("scanner-unavailable")
        if MediaScan.objects.filter(state__in=["blocked", "error", "missing"]).exists():
            issues.append("media-quarantine")
        if MediaScan.objects.filter(state="waiting", retry_at__lt=now-timedelta(minutes=5)).exists():
            issues.append("scan-backlog")
    if health["problems"] or health["activation"] or health["review"]:
        issues.append("finance")
    if not (health["manual"] or health["checkout"]):
        issues.append("checkout")
    if (PaymentNotice.objects.filter(push_status__in=["failed", "expired"],
                                     created_at__gte=now-timedelta(days=1)).exists()
            or PaymentNotice.objects.filter(push_status__in=["sending", "queued"],
                                            created_at__lt=now-timedelta(minutes=15)).exists()):
        issues.append("push-delivery")
    return issues


if sys.argv[1] == "publish":
    from django.core.cache import cache

    from apps.accounts.readiness import HEARTBEAT

    cache.set(HEARTBEAT, json.loads(sys.argv[2]), timeout=180)
elif sys.argv[1] == "visibility":
    from apps.accounts.release import visibility_digest
    print(visibility_digest())
elif sys.argv[1] in ("monitor", "offline"):
    print(json.dumps(monitor()))
elif sys.argv[1] == "scheduler":
    newest = max(p.stat().st_mtime for p in Path("/var/lib/celery").glob("schedule*"))
    if not 0 <= time.time()-newest < 600:
        sys.exit(1)
elif sys.argv[1] == "media":
    print(json.dumps(media()))
else:
    print(json.dumps(fingerprint()))
