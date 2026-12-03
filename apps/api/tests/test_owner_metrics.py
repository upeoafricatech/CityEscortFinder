from datetime import datetime, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.locations.models import Country
from apps.subscriptions.models import MembershipReceipt, Subscription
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
    assert prior["mrr"] == current["mrr"]
    assert owner_overview({"market": "TZ"})["net_receipts"] == "9,000"
