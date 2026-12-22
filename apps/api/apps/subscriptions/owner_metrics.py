import re
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Case, Count, Exists, F, Min, OuterRef, Sum, When
from django.db.models.functions import TruncMonth
from django.utils import timezone

from apps.accounts.roles import STAFF_IDENTITIES
from apps.locations.models import Area, City, Country, MassageAgency
from apps.profiles.models import Profile

from . import reminders
from .models import (
    DarajaSandboxPayment,
    OfflinePaymentSubmission,
    Subscription,
)
from .tax_records import capacity_payments, confirmed_receipts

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


def percent_change(current, prior):
    if not prior:
        return None
    return round((current - prior) * 100 / prior)


def month_choices(current, selected, count=18):
    options = []
    for step in range(count):
        point = shift_month(current, -step)
        options.append(
            {
                "value": point.strftime("%Y-%m"),
                "label": point.strftime("%B %Y"),
                "short": point.strftime("%b"),
            }
        )
    selected_value = selected.strftime("%Y-%m")
    if not any(item["value"] == selected_value for item in options):
        options.append(
            {
                "value": selected_value,
                "label": selected.strftime("%B %Y"),
                "short": selected.strftime("%b"),
            }
        )
    return options


def money(amount):
    rounded = Decimal(amount).quantize(Decimal("0.01"))
    return (
        f"{rounded:,.2f}"
        if rounded != rounded.to_integral_value()
        else f"{rounded:,.0f}"
    )


def bar(value, maximum):
    return round(value * 100 / maximum, 2) if maximum else 0


def counts_by(queryset, start, end, field):
    rows = (
        queryset.filter(created_at__gte=start, created_at__lt=end)
        .exclude(**{f"{field}__isnull": True})
        .order_by()
        .values(field)
        .annotate(total=Count("pk"))
    )
    return {row[field]: row["total"] for row in rows}


def place_rankings(current_counts, prior_counts, labelled, total):
    total = total or sum(current_counts.values())
    rows = []
    for key, name, context in labelled:
        current = current_counts.get(key, 0)
        if not current:
            continue
        prior = prior_counts.get(key, 0)
        rows.append(
            {
                "id": key,
                "name": name,
                "context": context,
                "current": current,
                "prior": prior,
                "change": percent_change(current, prior),
                "rate": round(current * 100 / total) if total else 0,
            }
        )
    rows.sort(key=lambda row: (-row["rate"], -row["current"], row["name"]))
    return rows[:8]


def active_places(mapping):
    return sum(1 for value in mapping.values() if value)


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
        subscription__owner_id__isnull=False, paid_at__lt=cutoff,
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


def parse_day(value):
    if not re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", value or ""):
        return None
    try:
        return datetime.fromisoformat(value).replace(tzinfo=REPORTING_ZONE)
    except ValueError:
        return None


def reporting_window(params, now):
    current = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month = select_month(params.get("month"), current)
    start_day = parse_day(params.get("start"))
    end_day = parse_day(params.get("end"))
    custom = False
    if start_day and end_day and start_day <= end_day <= today:
        month_start = start_day.replace(day=1)
        last = shift_month(month_start, 1) - timedelta(days=1)
        if start_day.day == 1 and end_day.date() == last.date():
            month = select_month(month_start.strftime("%Y-%m"), current)
        else:
            custom = True
            month = select_month(end_day.replace(day=1).strftime("%Y-%m"), current)
    cutoff = min(shift_month(month, 1), now)
    previous = shift_month(month, -1)
    if custom:
        period_start = start_day
        period_end = min(end_day + timedelta(days=1), now)
        span = period_end - period_start
        prior_start = period_start - span
        prior_end = period_start
        comparison = f"{prior_start:%d %b} to {(prior_end - timedelta(days=1)):%d %b}"
        month_range = f"{start_day:%d %b, %Y} to {end_day:%d %b, %Y}"
        range_start = start_day.strftime("%Y-%m-%d")
        range_end = end_day.strftime("%Y-%m-%d")
        month_label = month_range
    else:
        period_start = month
        period_end = cutoff
        prior_start = previous
        prior_end = min(month, previous + (cutoff - month)) if month == current else month
        comparison = (
            f"{previous:%b}, same elapsed days"
            if month == current
            else previous.strftime("%B")
        )
        last = shift_month(month, 1) - timedelta(days=1)
        month_range = f"{month:%d %b, %Y} to {last:%d %b, %Y}"
        range_start = month.strftime("%Y-%m-%d")
        range_end = last.strftime("%Y-%m-%d")
        month_label = month.strftime("%B %Y")
    return {
        "current": current,
        "today": today.strftime("%Y-%m-%d"),
        "min_day": shift_month(current, -17).strftime("%Y-%m-%d"),
        "month": month,
        "cutoff": cutoff,
        "previous": previous,
        "custom": custom,
        "period_start": period_start,
        "period_end": period_end,
        "prior_start": prior_start,
        "prior_end": prior_end,
        "comparison_label": comparison,
        "month_range": month_range,
        "month_label": month_label,
        "range_start": range_start,
        "range_end": range_end,
    }


def owner_overview(params):
    now = timezone.now().astimezone(REPORTING_ZONE)
    window = reporting_window(params, now)
    current = window["current"]
    month = window["month"]
    cutoff = window["cutoff"]
    previous = window["previous"]
    period_start = window["period_start"]
    period_end = window["period_end"]
    prior_start = window["prior_start"]
    prior_end = window["prior_end"]
    oldest = shift_month(month, -11)
    months = [shift_month(oldest, index) for index in range(12)]

    markets = list(Country.objects.filter(listed_in_directory=True).order_by("name"))
    market = next((item for item in markets if item.pk == params.get("market")), None)
    market = (
        market
        or next((item for item in markets if item.pk == "KE"), None)
        or (markets[0] if markets else None)
    )
    market_code = market.pk if market else None
    currency = market.currency if market else ""
    receipts = confirmed_receipts().filter(subscription__country_id=market_code, currency=currency)
    accounts = get_user_model().objects.exclude(STAFF_IDENTITIES).filter(trashed_at__isnull=True)
    payments = by_month(receipts, "paid_at", Sum("amount"), oldest, cutoff)
    extras = capacity_payments().filter(term__country_id=market_code, currency=currency)
    for point, extra in by_month(extras, "paid_at", Sum("quoted_amount"), oldest, cutoff).items():
        payments[point] = payments.get(point, ZERO) + extra

    def extra_total(start, end):
        return extras.filter(paid_at__gte=start, paid_at__lt=end).aggregate(value=Sum("quoted_amount"))["value"] or ZERO

    capacity_cash = extra_total(period_start, period_end)
    refunds = by_month(receipts, "refunded_at", Sum("refunded_amount"), oldest, cutoff)
    signups = by_month(accounts, "date_joined", Count("pk"), oldest, cutoff)
    if window["custom"]:
        new_signups = accounts.filter(
            date_joined__gte=period_start, date_joined__lt=period_end
        ).count()
        received_now = receipts.filter(
            paid_at__gte=period_start, paid_at__lt=period_end
        ).aggregate(value=Sum("amount"))["value"] or ZERO
        received_now += capacity_cash
        refunded_now = receipts.filter(
            refunded_at__gte=period_start, refunded_at__lt=period_end
        ).aggregate(value=Sum("refunded_amount"))["value"] or ZERO
    else:
        new_signups = signups.get(month, 0)
        received_now = payments.get(month, ZERO)
        refunded_now = refunds.get(month, ZERO)
    prior_signups = accounts.filter(
        date_joined__gte=prior_start, date_joined__lt=prior_end
    ).count()
    signup_change = percent_change(new_signups, prior_signups)
    prior_received = receipts.filter(
        paid_at__gte=prior_start, paid_at__lt=prior_end
    ).aggregate(value=Sum("amount"))["value"] or ZERO
    prior_received += extra_total(prior_start, prior_end)
    prior_refunded = receipts.filter(
        refunded_at__gte=prior_start, refunded_at__lt=prior_end
    ).aggregate(value=Sum("refunded_amount"))["value"] or ZERO
    revenue_change = percent_change(
        received_now - refunded_now, prior_received - prior_refunded
    )
    comparison_label = window["comparison_label"]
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
                "month": point.strftime("%Y-%m"),
                "date": point.strftime("%B %Y"),
                "received": money(received),
                "refunded": money(refunded),
                "net": money(received - refunded),
                "joined": joined,
                "receipt_bar": bar(received, maximum_cash),
                "refund_bar": bar(refunded, maximum_cash),
                "signup_bar": bar(joined, maximum_signups),
                "selected": period_start.replace(
                    day=1, hour=0, minute=0, second=0, microsecond=0
                )
                <= point
                <= (period_end - timedelta(microseconds=1)).replace(
                    day=1, hour=0, minute=0, second=0, microsecond=0
                ),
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
    scoped = Profile.objects.available().filter(city__region__country_id=market_code)
    if not market:
        scoped = scoped.none()
    live_agencies = MassageAgency.published().filter(city__region__country_id=market_code).count() if market else 0
    new_listings = scoped.filter(
        created_at__gte=period_start, created_at__lt=period_end
    ).count()
    prior_listings = scoped.filter(
        created_at__gte=prior_start, created_at__lt=prior_end
    ).count()
    city_now = counts_by(scoped, period_start, period_end, "city_id")
    city_prior = counts_by(scoped, prior_start, prior_end, "city_id")
    area_now = counts_by(scoped, period_start, period_end, "area_id")
    area_prior = counts_by(scoped, prior_start, prior_end, "area_id")
    cities = place_rankings(
        city_now,
        city_prior,
        [
            (item.pk, item.name, item.region.name)
            for item in City.objects.filter(
                pk__in=set(city_now) | set(city_prior)
            ).select_related("region")
        ],
        new_listings,
    )
    areas = place_rankings(
        area_now,
        area_prior,
        [
            (item.pk, item.name, item.city.name)
            for item in Area.objects.filter(
                pk__in=set(area_now) | set(area_prior)
            ).select_related("city")
        ],
        new_listings,
    )
    leader = areas[0] if areas else None
    collected = receipts.filter(paid_at__gte=period_start, paid_at__lt=period_end)
    receipt_count = collected.count()
    plan_rows = (
        collected
        .order_by()
        .values("subscription__plan__name", "subscription__plan__slug", "term_days")
        .annotate(total=Count("pk"), paid=Sum("amount"), refunded=Sum("refunded_amount"))
        .order_by("-paid")[:5]
    )
    plans = [
        {
            "name": row["subscription__plan__name"] or "Membership",
            "slug": row["subscription__plan__slug"],
            "days": row["term_days"],
            "term": f"{row['term_days']} days",
            "total": row["total"],
            "paid": money(row["paid"] or ZERO),
            "refunded": money(row["refunded"] or ZERO),
        }
        for row in plan_rows
    ]
    recent = []
    for item in collected.select_related(
        "subscription__owner", "subscription__plan"
    ).order_by("-paid_at")[:5]:
        subscription = item.subscription
        recent.append(
            {
                "id": item.pk,
                "subscription_id": subscription.pk,
                "reference": item.reference,
                "account": subscription.owner.email if subscription.owner_id else "Deleted account",
                "plan": subscription.plan.name if subscription.plan_id else "Membership",
                "amount": money(item.amount),
                "status": ("expired" if subscription.status == "active" and subscription.ends_at <= now
                           else "scheduled" if subscription.status == "active" and subscription.starts_at > now
                           else subscription.status),
                "when": item.paid_at.astimezone(REPORTING_ZONE).strftime("%d %b %Y · %H:%M EAT"),
            }
        )
    plan_mix = list(
        Subscription.objects.filter(
            country_id=market_code,
            status=Subscription.Status.ACTIVE,
            starts_at__lte=now,
            ends_at__gt=now,
        )
        .values("plan_id", "plan__name", "plan__slug")
        .annotate(total=Count("pk"))
        .order_by("-total", "plan__name", "plan_id")
    )
    mix_total = sum(row["total"] for row in plan_mix)
    palette = ("#504b9b", "#b05183", "#2e86a3", "#bc652a")
    colors = {"agency-diamond": "#008677", "regular": "#657797", "vip": "#e5a32a", "vvip": "#74328b"}
    segments = []
    counted = 0
    for index, row in enumerate(plan_mix):
        count = row["total"]
        start = counted * 100 / mix_total
        counted += count
        end = counted * 100 / mix_total
        segments.append(
            {
                "label": row["plan__name"] or "No plan assigned",
                "slug": row["plan__slug"],
                "color": colors.get(row["plan__slug"], palette[index % len(palette)]),
                "count": count,
                "share": round(count * 100 / mix_total, 1),
                "start": start,
                "end": end,
            }
        )
    sandbox = settings.APP_ENV != "production"
    last_day = min(parse_day(window["range_end"]), now)
    caption = last_day.strftime("%d %b %Y")
    if period_start.date() != last_day.date():
        caption = f"{period_start:%d %b %Y} – {caption}"
    return {
        "markets": markets,
        "market_code": market_code or "",
        "live_agencies": live_agencies,
        "waiting": reminders.unpaid().count(),
        "pending": OfflinePaymentSubmission.with_receipt_status().filter(
            confirmed=False, rejected_at__isnull=True,
        ).count(),
        "stk_review": DarajaSandboxPayment.current_environment().filter(status="review").count(),
        "sandbox": sandbox,
        "range_caption": caption,
        "trend_end": month.strftime("%b %Y"),
        "as_of": now.strftime("%d %b %Y · %H:%M EAT"),
        "last_day": last_day.date().isoformat(),
        "market_name": market.name if market else "",
        "currency": currency,
        "month": month.strftime("%Y-%m"),
        "month_label": window["month_label"],
        "month_range": window["month_range"],
        "range_start": window["range_start"],
        "range_end": window["range_end"],
        "custom_range": window["custom"],
        "today": window["today"],
        "min_day": window["min_day"],
        "month_options": month_choices(current, month),
        "max_month": current.strftime("%Y-%m"),
        "comparison_label": comparison_label,
        "net_receipts": money(received_now - refunded_now),
        "received": money(received_now),
        "capacity_cash": money(capacity_cash) if capacity_cash else "",
        "refunded": money(refunded_now),
        "has_period_cash": bool(received_now or refunded_now),
        "revenue_change": revenue_change,
        "mrr": money(paid_mrr),
        "arr": money(paid_mrr * 12),
        "has_cash": bool(maximum_cash),
        "has_signups": bool(maximum_signups),
        "signups": new_signups,
        "signup_change": signup_change,
        "trend": trend,
        "renewals": renewal_gaps(receipts, period_start, period_end),
        "tiers": [
            {
                "label": label,
                "total": live_counts.get(key, 0),
                "share": bar(live_counts.get(key, 0), live_total),
            }
            for key, label in (("", "Regular"), ("vip", "VIP"), ("vvip", "VVIP"))
        ],
        "live_total": live_total,
        "new_listings": new_listings,
        "listing_change": percent_change(new_listings, prior_listings),
        "active_cities": active_places(city_now),
        "active_city_change": percent_change(
            active_places(city_now), active_places(city_prior)
        ),
        "active_areas": active_places(area_now),
        "active_area_change": percent_change(
            active_places(area_now), active_places(area_prior)
        ),
        "cities": cities,
        "areas": areas,
        "leader_name": leader["name"] if leader else "",
        "leader_context": leader["context"] if leader else "",
        "leader_share": leader["rate"] if leader else 0,
        "previous_month": previous.strftime("%Y-%m"),
        "current_month": current.strftime("%Y-%m"),
        "receipt_count": receipt_count,
        "chart_max": money(maximum_cash),
        "plans": plans,
        "plan_total": collected
        .order_by()
        .values("subscription__plan__name", "subscription__plan__slug", "term_days")
        .distinct()
        .count(),
        "recent": recent,
        "segments": segments,
        "segment_total": mix_total,
        "segment_gradient": ", ".join(
            f"{item['color']} {item['start']:.4f}% {item['end']:.4f}%" for item in segments
        )
        or "var(--track) 0% 100%",
    }
