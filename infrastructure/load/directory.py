"""Run only with the isolated tmpfs PostgreSQL harness described in TESTING.md."""
import json
import os
import statistics
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from http.client import HTTPConnection, HTTPException

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()


def seed():
    from apps.accounts.models import User
    from apps.locations.models import City, Country, Region
    from apps.profiles.models import Profile, ProfileVideo
    from apps.subscriptions.models import MembershipPlan, Subscription
    from django.conf import settings
    from django.db import connection, transaction
    from django.utils import timezone

    if (settings.APP_ENV != "test" or connection.settings_dict["NAME"] != "phase8_disposable"
            or connection.settings_dict["HOST"] != "127.0.0.1" or User.objects.exists()):
        raise RuntimeError("Requires an empty disposable test database")
    now = timezone.now()
    with transaction.atomic():
        country = Country.objects.create(code="QX", name="Fixture", currency="KES", enabled=True)
        region = Region.objects.create(country=country, name="Region")
        cities = [City.objects.create(region=region, name=f"Town {i}") for i in range(10)]
        plans = [MembershipPlan.objects.create(slug=f"fixture-{i}", name=f"Fixture {i}", directory_tier=tier)
                 for i, tier in enumerate(["", "vip", "vvip"])]
        for offset in range(0, 10000, 500):
            users = User.objects.bulk_create([User(email=f"load{i}@example.invalid", password="!",
                email_verified_at=now, adult_policy_acknowledged_at=now) for i in range(offset, offset+500)])
            people = Profile.objects.bulk_create([Profile(owner=u, city=cities[i % 10], display_name=f"Demo {i}",
                age_verified_at=now, identity_verified_at=now, publication_consent=True, paused=False,
                moderation_status="approved") for i, u in enumerate(users, offset)])
            Subscription.objects.bulk_create([Subscription(owner=u, country=country, plan=plans[i % 3],
                starts_at=now-timedelta(days=1), ends_at=now+timedelta(days=2), status="active")
                for i, u in enumerate(users, offset)])
            ProfileVideo.objects.bulk_create([ProfileVideo(profile=p, title="Demo", status="approved",
                consented_at=now, data=b"metadata-only") for p in people[::5]])
    with connection.cursor() as cursor:
        cursor.execute("ANALYZE")
    print("Eligible", Profile.objects.published().count(), "clips", ProfileVideo.published().count(), flush=True)


def run(total, clients):
    from apps.profiles.models import Profile

    ids = list(Profile.objects.order_by("pk").values_list("pk", flat=True))
    if len(ids) != 10000 or not 1 <= total <= len(ids) or not 1 <= clients <= 32:
        raise RuntimeError("Unexpected fixture size")

    def get(i):
        route = "profiles/" + str(ids[i % len(ids)]) + "/"
        group = "detail"
        if i % 100 == 0:
            route, group = "profiles/featured/?tier=all&shuffle=" + str(i+1), "featured"
        elif i % 10 == 1:
            route, group = "profiles/?page=" + str(1 + i % 400), "directory"
        elif i % 20 == 2:
            route, group = "videos/?page=" + str(1 + i % 80), "videos"
        start = time.monotonic()
        client = HTTPConnection("127.0.0.1", 8000, timeout=30)
        try:
            client.request("GET", "/api/v1/" + route, headers={"Host": "localhost"})
            response = client.getresponse()
            data = json.loads(response.read())
            ok = response.status == 200 and (data["id"] == str(ids[i]) if group == "detail" else bool(data["results"]))
        except (OSError, HTTPException, ValueError, KeyError, TypeError):
            ok = False
        finally:
            client.close()
        return group, ok, (time.monotonic()-start)*1000

    start = time.monotonic()
    times = defaultdict(list)
    errors = 0
    with ThreadPoolExecutor(max_workers=clients) as pool:
        for i, (group, ok, ms) in enumerate(pool.map(get, range(total)), 1):
            times[group].append(ms)
            errors += int(not ok)
            if i % 1000 == 0 or i == 100:
                print(i, "errors", errors, "seconds", round(time.monotonic()-start, 1), flush=True)
                if errors > 20:
                    raise RuntimeError("Stop after excessive failures")
    print("Requests per second", round(total/(time.monotonic()-start), 1))
    for group, values in times.items():
        print(group, len(values), "median/p95 ms", round(statistics.median(values)),
              round(sorted(values)[int(.95*len(values))]))
    return int(bool(errors))


if __name__ == "__main__":
    if sys.argv[1] == "seed":
        seed()
    else:
        sys.exit(run(int(sys.argv[1]), int(sys.argv[2])))
