from datetime import datetime, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.locations.models import Area, City, Country, Region
from apps.profiles.models import Profile
from apps.subscriptions.models import MembershipPlan, MembershipReceipt, Subscription
from apps.subscriptions.owner_metrics import REPORTING_ZONE, owner_overview


def at(month, day):
    return datetime(2026, month, day, 12, tzinfo=REPORTING_ZONE)


@pytest.mark.django_db
def test_overview_uses_receipts_currency_paid_terms_and_matured_renewals(monkeypatch):
    monkeypatch.setattr(
        "apps.subscriptions.owner_metrics.timezone.now", lambda: at(12, 20)
    )
    kenya = Country.objects.create(
        code="KE", name="Kenya", currency="KES", listed_in_directory=True
    )
    tanzania = Country.objects.create(
        code="TZ", name="Tanzania", currency="TZS", listed_in_directory=True
    )
    users = get_user_model().objects
    owner = users.create_user("owner@example.test", date_joined=at(11, 3))
    lapsed = users.create_user("lapsed@example.test", date_joined=at(11, 25))
    monthly = users.create_user("monthly@example.test", date_joined=at(10, 1))
    recent = users.create_user("recent@example.test", date_joined=at(12, 18))
    other = users.create_user("other@example.test", date_joined=at(12, 1))
    users.create_superuser(
        "staff@example.test", "Test-password-4823", date_joined=at(12, 2)
    )

    def receipt(
        user, market, starts, days, amount, *, paid=None, refund_at=None, refund=0
    ):
        ends = starts + timedelta(days=days)
        subscription = Subscription.objects.create(
            owner=user,
            country=market,
            starts_at=starts,
            ends_at=ends,
            status=Subscription.Status.ACTIVE
            if ends > at(12, 20)
            else Subscription.Status.EXPIRED,
        )
        return MembershipReceipt.objects.create(
            subscription=subscription,
            reference=str(subscription.pk),
            term_days=days,
            amount=amount,
            paid_at=paid or starts,
            refunded_at=refund_at,
            refunded_amount=refund,
        )

    receipt(owner, kenya, at(11, 26), 7, 300)
    receipt(
        owner,
        kenya,
        at(12, 3),
        30,
        1200,
        paid=at(12, 2),
        refund_at=at(12, 5),
        refund=200,
    )
    receipt(lapsed, kenya, at(11, 29), 7, 300)
    receipt(monthly, kenya, at(11, 9), 30, 500)
    receipt(recent, kenya, at(12, 18), 7, 350)
    receipt(other, tanzania, at(12, 18), 30, 9000)
    Subscription.objects.create(
        owner=lapsed,
        country=kenya,
        starts_at=at(12, 18),
        ends_at=at(12, 28),
        status=Subscription.Status.ACTIVE,
    )

    current = owner_overview({"month": "2026-12", "market": "KE"})
    assert current["currency"] == "KES"
    assert current["net_receipts"] == "1,350"
    assert current["received"] == "1,550" and current["refunded"] == "200"
    assert current["revenue_change"] == 170
    assert current["comparison_label"] == "Nov, same elapsed days"
    assert current["month_options"][0]["value"] == "2026-12"
    assert current["mrr"] == "2,500"
    assert current["arr"] == "30,000"
    assert current["signups"] == 2 and current["signup_change"] == 100
    assert current["renewals"] == [
        {"label": "Weekly", "renewed": 1, "lapsed": 1},
        {"label": "Monthly", "renewed": 0, "lapsed": 1},
    ]
    assert current["trend"][-1]["refunded"] == "200"
    prior = owner_overview({"month": "2026-11", "market": "KE"})
    assert prior["net_receipts"] == "1,100"
    assert prior["revenue_change"] is None
    assert prior["comparison_label"] == "October"
    assert prior["mrr"] == current["mrr"]
    assert owner_overview({"market": "TZ"})["net_receipts"] == "9,000"
    same = owner_overview(
        {"market": "KE", "start": "2026-12-01", "end": "2026-12-31"}
    )
    assert same["net_receipts"] == current["net_receipts"]
    assert same["comparison_label"] == "Nov, same elapsed days"
    assert same["custom_range"] is False
    november = owner_overview(
        {"market": "KE", "start": "2026-11-01", "end": "2026-11-30"}
    )
    assert november["net_receipts"] == prior["net_receipts"]
    assert november["comparison_label"] == "October"
    assert november["custom_range"] is False
    spanned = owner_overview(
        {"market": "KE", "start": "2026-12-01", "end": "2026-12-04"}
    )
    assert spanned["custom_range"] is True
    assert spanned["net_receipts"] == "1,200"
    assert spanned["signups"] == 1
    assert spanned["month_range"] == "01 Dec, 2026 to 04 Dec, 2026"


@pytest.mark.django_db
def test_overview_ranks_cities_and_neighbourhoods_by_new_listings(monkeypatch):
    monkeypatch.setattr(
        "apps.subscriptions.owner_metrics.timezone.now", lambda: at(12, 20)
    )
    kenya = Country.objects.create(
        code="KE", name="Kenya", currency="KES", listed_in_directory=True
    )
    nairobi_region = Region.objects.create(country=kenya, name="Nairobi")
    coast = Region.objects.create(country=kenya, name="Coast")
    nairobi = City.objects.create(region=nairobi_region, name="Nairobi")
    mombasa = City.objects.create(region=coast, name="Mombasa")
    kilimani = Area.objects.create(city=nairobi, name="Kilimani")
    westlands = Area.objects.create(city=nairobi, name="Westlands")
    nyali = Area.objects.create(city=mombasa, name="Nyali")
    users = get_user_model().objects

    def listing(name, city, area, month, day):
        profile = Profile.objects.create(
            owner=users.create_user(f"{name}@example.test"),
            city=city,
            area=area,
            display_name=name,
        )
        Profile.objects.filter(pk=profile.pk).update(created_at=at(month, day))

    listing("a", nairobi, kilimani, 12, 2)
    listing("b", nairobi, kilimani, 12, 8)
    listing("c", nairobi, westlands, 12, 11)
    listing("d", mombasa, nyali, 12, 16)
    listing("e", nairobi, kilimani, 11, 4)

    current = owner_overview({"month": "2026-12", "market": "KE"})
    assert current["new_listings"] == 4
    assert current["listing_change"] == 300
    assert current["active_cities"] == 2
    assert current["active_areas"] == 3
    assert current["cities"][0]["name"] == "Nairobi"
    assert current["cities"][0]["rate"] == 75
    assert current["areas"][0]["name"] == "Kilimani"
    assert current["areas"][0]["context"] == "Nairobi"
    assert current["leader_name"] == "Kilimani"
    assert current["leader_share"] == 50
    assert owner_overview({"month": "2026-11", "market": "KE"})["listing_change"] is None


@pytest.mark.django_db
def test_overview_subscription_mix_counts_current_terms_by_plan_and_market(monkeypatch):
    now = at(12, 20)
    monkeypatch.setattr("apps.subscriptions.owner_metrics.timezone.now", lambda: now)
    kenya = Country.objects.create(code="KE", name="Kenya", currency="KES", listed_in_directory=True)
    tanzania = Country.objects.create(code="TZ", name="Tanzania", currency="TZS", listed_in_directory=True)
    uganda = Country.objects.create(code="UG", name="Uganda", currency="UGX", listed_in_directory=True)
    regular = MembershipPlan.objects.create(slug="regular", name="Regular")
    vip = MembershipPlan.objects.create(slug="vip", name="VIP")
    diamond = MembershipPlan.objects.create(slug="agency-diamond", name="Agency Diamond")
    owner = get_user_model().objects.create_user("mix@example.test")
    for country, plan, status, start, end in [
        (kenya, vip, Subscription.Status.ACTIVE, 19, 29),
        (kenya, vip, Subscription.Status.ACTIVE, 20, 30),
        (kenya, regular, Subscription.Status.ACTIVE, 18, 28),
        (kenya, diamond, Subscription.Status.ACTIVE, 14, 20),
        (kenya, diamond, Subscription.Status.ACTIVE, 21, 31),
        (kenya, diamond, Subscription.Status.PENDING, 19, 29),
        (tanzania, diamond, Subscription.Status.ACTIVE, 19, 29),
    ]:
        Subscription.objects.create(
            owner=owner, country=country, plan=plan, status=status,
            starts_at=at(12, start), ends_at=at(12, end),
        )

    kenya_metrics = owner_overview({"market": kenya.pk, "month": "2026-11"})
    assert kenya_metrics["segment_total"] == 3
    assert [
        (item["label"], item["count"], item["share"]) for item in kenya_metrics["segments"]
    ] == [("VIP", 2, 66.7), ("Regular", 1, 33.3)]
    assert kenya_metrics["segment_gradient"].endswith("100.0000%")
    assert owner_overview({"market": tanzania.pk})["segments"][0]["share"] == 100
    assert owner_overview({"market": uganda.pk})["segments"] == []
