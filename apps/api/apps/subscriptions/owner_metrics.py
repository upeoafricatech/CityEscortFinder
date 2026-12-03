import re
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db.models import Case, Count, Exists, F, Min, OuterRef, Sum, When
from django.db.models.functions import TruncMonth
from django.utils import timezone

from apps.locations.models import Country
from apps.profiles.models import Profile

from .models import MembershipReceipt, Subscription

REPORTING_ZONE = ZoneInfo("Africa/Nairobi")
GRACE = timedelta(days=7)
ZERO = Decimal("0")


def shift_month(month, steps):
    year, offset = divmod(month.year * 12 + month.month - 1 + steps, 12)
    return month.replace(year=year, month=offset + 1)


def select_month(value, current):
    if re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", value or ""):
        chosen = datetime.fromisoformat(f"{value}-01").replace(tzinfo=REPORTING_ZONE)
        if chosen <= current:
            return chosen
    return current


def by_month(queryset, date_field, aggregate, start, end):
    rows = (
        queryset.filter(**{f"{date_field}__gte": start, f"{date_field}__lt": end})
        .order_by()
        .annotate(month=TruncMonth(date_field, tzinfo=REPORTING_ZONE))
        .values("month")
        .annotate(value=aggregate)
    )
    return {row["month"]: row["value"] for row in rows}


def money(amount):
    rounded = Decimal(amount).quantize(Decimal("0.01"))
    return (
        f"{rounded:,.2f}"
        if rounded != rounded.to_integral_value()
        else f"{rounded:,.0f}"
    )


def bar(value, maximum):
    return round(value * 100 / maximum, 2) if maximum else 0


def active_run_rate(receipts, now):
    rows = (
        receipts.filter(
            paid_at__lte=now,
            subscription__status=Subscription.Status.ACTIVE,
            subscription__starts_at__lte=now,
            subscription__ends_at__gt=now,
        )
        .exclude(refunded_at__lte=now, refunded_amount=F("amount"))
        .order_by(
            "subscription__owner_id", "-subscription__starts_at", "-paid_at", "-pk"
        )
        .values_list(
            "subscription__owner_id",
            "amount",
            "term_days",
            "refunded_at",
            "refunded_amount",
        )
    )
    mrr = ZERO
    seen = set()
    for owner, amount, days, refunded_at, refunded in rows.iterator():
        if owner in seen:
            continue
        seen.add(owner)
        net = amount - refunded if refunded_at and refunded_at <= now else amount
        mrr += net * 30 / days
    return mrr


def renewal_gaps(receipts, month, cutoff):
    paid = receipts.filter(
        paid_at__lt=cutoff,
        subscription__status__in=(
            Subscription.Status.ACTIVE,
            Subscription.Status.EXPIRED,
        ),
    ).exclude(refunded_at__lt=cutoff, refunded_amount=F("amount"))
    follow_on = paid.filter(
        subscription__owner_id=OuterRef("subscription__owner_id"),
        subscription__starts_at__gt=OuterRef("subscription__starts_at"),
        subscription__ends_at__gt=OuterRef("subscription__ends_at"),
        subscription__starts_at__lte=OuterRef("grace_end"),
        paid_at__lte=OuterRef("grace_end"),
    )
    rows = (
        paid.filter(
            term_days__in=(7, 30),
            subscription__ends_at__gte=month,
            subscription__ends_at__lt=cutoff - GRACE,
        )
        .annotate(grace_end=F("subscription__ends_at") + GRACE)
        .annotate(renewed=Exists(follow_on))
        .order_by()
        .values("term_days", "subscription__owner_id")
        .annotate(all_renewed=Min(Case(When(renewed=True, then=1), default=0)))
    )
    totals = {(days, renewed): 0 for days in (7, 30) for renewed in (False, True)}
    for row in rows.iterator():
        totals[row["term_days"], bool(row["all_renewed"])] += 1
    return [
        {"label": label, "renewed": totals[days, True], "lapsed": totals[days, False]}
        for days, label in ((7, "Weekly"), (30, "Monthly"))
    ]


def owner_overview(params):
    now = timezone.now().astimezone(REPORTING_ZONE)
    current = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    month = select_month(params.get("month"), current)
    cutoff = min(shift_month(month, 1), now)
    previous = shift_month(month, -1)
    oldest = shift_month(month, -5)
    months = [shift_month(oldest, index) for index in range(6)]

    markets = list(Country.objects.filter(listed_in_directory=True).order_by("name"))
    market = next((item for item in markets if item.pk == params.get("market")), None)
    market = (
        market
        or next((item for item in markets if item.pk == "KE"), None)
        or (markets[0] if markets else None)
    )
    market_code = market.pk if market else None
    currency = market.currency if market else ""
    receipts = MembershipReceipt.objects.filter(
        subscription__country_id=market_code, currency=currency
    )
    accounts = get_user_model().objects.filter(is_staff=False, is_superuser=False)
    payments = by_month(receipts, "paid_at", Sum("amount"), oldest, cutoff)
    refunds = by_month(receipts, "refunded_at", Sum("refunded_amount"), oldest, cutoff)
    signups = by_month(accounts, "date_joined", Count("pk"), oldest, cutoff)
    prior_cutoff = (
        min(month, previous + (cutoff - month)) if month == current else month
    )
    prior_signups = accounts.filter(
        date_joined__gte=previous, date_joined__lt=prior_cutoff
    ).count()
    new_signups = signups.get(month, 0)
    signup_change = (
        round((new_signups - prior_signups) * 100 / prior_signups)
        if prior_signups
        else None
    )
    maximum_cash = max([ZERO, *payments.values(), *refunds.values()])
    maximum_signups = max([0, *signups.values()])
    trend = []
    for point in months:
        received, refunded, joined = (
            payments.get(point, ZERO),
            refunds.get(point, ZERO),
            signups.get(point, 0),
        )
        trend.append(
            {
                "label": point.strftime("%b"),
                "date": point.strftime("%B %Y"),
                "received": money(received),
                "refunded": money(refunded),
                "joined": joined,
                "receipt_bar": bar(received, maximum_cash),
                "refund_bar": bar(refunded, maximum_cash),
                "signup_bar": bar(joined, maximum_signups),
                "selected": point == month,
            }
        )
    live_rows = (
        Profile.objects.published(at=now)
        .filter(city__region__country_id=market_code)
        .with_directory_tier(at=now)
        .order_by()
        .values("directory_tier")
        .annotate(total=Count("pk"))
    )
    live_counts = {row["directory_tier"]: row["total"] for row in live_rows}
    live_total = sum(live_counts.values())
    paid_mrr = active_run_rate(receipts, now)
    return {
        "markets": markets,
        "market_code": market_code,
        "currency": currency,
        "month": month.strftime("%Y-%m"),
        "month_label": month.strftime("%B %Y"),
        "max_month": current.strftime("%Y-%m"),
        "net_receipts": money(payments.get(month, ZERO) - refunds.get(month, ZERO)),
        "mrr": money(paid_mrr),
        "arr": money(paid_mrr * 12),
        "has_cash": bool(maximum_cash),
        "signups": new_signups,
        "signup_change": signup_change,
        "trend": trend,
        "renewals": renewal_gaps(receipts, month, cutoff),
        "tiers": [
            {
                "label": label,
                "total": live_counts.get(key, 0),
                "share": bar(live_counts.get(key, 0), live_total),
            }
            for key, label in (("", "Regular"), ("vip", "VIP"), ("vvip", "VVIP"))
        ],
        "live_total": live_total,
    }
