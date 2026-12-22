"""Private KES cash report. No bank credentials, personal identifiers or tax estimates."""
import csv
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from heapq import merge

from django import forms
from django.db.models import Count, Exists, OuterRef, Subquery, Sum
from django.db.models.functions import TruncMonth
from django.http import StreamingHttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from apps.accounts.models import PlatformSettings

from .models import TaxDocumentLink
from .owner_metrics import REPORTING_ZONE
from .receipt_image import with_method
from .tax_records import capacity_payments, confirmed_receipts


class Period(forms.Form):
    start = forms.DateField(input_formats=["%Y-%m-%d"])
    end = forms.DateField(input_formats=["%Y-%m-%d"])

    def clean(self):
        data = super().clean()
        if "start" in data and "end" in data:
            start, end = data["start"], data["end"]
            if start < date(1900, 1, 1) or end < start or end > timezone.localdate(timezone=REPORTING_ZONE):
                raise forms.ValidationError("Choose a valid period ending today or earlier.")
        return data


@dataclass
class Totals:
    memberships: Decimal = Decimal(0)
    extras: Decimal = Decimal(0)
    refunds: Decimal = Decimal(0)
    count: int = 0
    unmatched: int = 0

    @property
    def collected(self):
        return self.memberships + self.extras

    @property
    def net(self):
        return self.collected - self.refunds

    def add(self, category, row):
        setattr(self, category, getattr(self, category) + row["total"])
        self.count += row["events"]
        self.unmatched += row["missing"]


def sources(start, end):
    receipts = confirmed_receipts().filter(subscription__country_id="KE", currency="KES")
    extras = capacity_payments().filter(term__country_id="KE", currency="KES")
    for category, queryset, timestamp, amount in (
        ("memberships", receipts, "paid_at", "amount"),
        ("extras", extras, "paid_at", "quoted_amount"),
        ("refunds", receipts.filter(refunded_amount__gt=0), "refunded_at", "refunded_amount"),
    ):
        records = queryset.filter(**{timestamp+"__gte": start, timestamp+"__lt": end})
        source = "capacity" if category == "extras" else "receipt"
        links = TaxDocumentLink.objects.filter(
            **{source: OuterRef("pk")}, kind="credit" if category == "refunds" else "invoice",
        )
        yield category, records, timestamp, amount, links


def summarize(rows):
    totals = Totals()
    months = {}
    for category, records, timestamp, amount, links in rows:
        groups = records.order_by().annotate(
            month=TruncMonth(timestamp, tzinfo=REPORTING_ZONE)
        ).values("month").annotate(
            total=Sum(amount), events=Count("pk"), missing=Count("pk", filter=~Exists(links)),
        )
        for group in groups:
            totals.add(category, group)
            months.setdefault(group["month"], Totals()).add(category, group)
    return totals, sorted(months.items(), reverse=True)


def spreadsheet_text(value):
    # Quoting CSV fields alone does not stop spreadsheet formulas.
    text = " ".join(value.split())
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def export_rows(category, records, timestamp, amount, links):
    extra = category == "extras"
    refund = category == "refunds"
    if not extra:
        records = with_method(records).select_related("subscription__plan")
    rows = records.annotate(document=Subquery(links.values("number")[:1])).order_by(timestamp, "pk")
    for row in rows.iterator(chunk_size=500):
        when = getattr(row, timestamp).astimezone(REPORTING_ZONE)
        plan = None if extra else row.subscription.plan
        reference = row.payment_reference if extra else row.reference
        value = getattr(row, amount)
        yield when, [
            when.strftime("%Y-%m-%d %H:%M:%S"),
            "Extra agency places" if extra else "Membership refund" if refund else "Membership",
            f"CAP-{row.pk}" if extra else f"R-{row.pk:08d}",
            "Agency" if extra or (plan and plan.audience == "organisation") else "Individual" if plan else "",
            "" if extra else spreadsheet_text(row.issued_plan or (plan.name if plan else "")),
            "Not recorded" if extra else spreadsheet_text(row.payment_method),
            spreadsheet_text(reference), "KES", f"{-value if refund else value:.2f}",
            "Credit note" if refund else "Invoice", spreadsheet_text(row.document or ""),
        ]


class CsvBuffer:
    def write(self, value):
        return value


def csv_lines(rows):
    writer = csv.writer(CsvBuffer())
    yield writer.writerow(["Time (EAT)", "Type", "Record", "Account type", "Plan", "Original method",
                           "Payment reference", "Currency", "Signed amount", "Document type", "eTIMS reference"])
    for _, values in merge(*(export_rows(*source) for source in rows), key=lambda pair: pair[0]):
        yield writer.writerow(values)


@require_GET
def report(request, site):
    today = timezone.localdate(timezone=REPORTING_ZONE)
    month = today.replace(day=1)
    # Begin after the same date last year, treating leap day as the end of February.
    day = 28 if (today.month, today.day) == (2, 29) else today.day
    rolling_start = today.replace(year=today.year - 1, day=day) + timedelta(days=1)
    previous = month - timedelta(days=1)
    presets = [
        ("This month", month, today),
        ("Last month", previous.replace(day=1), previous),
        ("Year to date", today.replace(day=1, month=1), today),
        ("Last 12 months", rolling_start, today),
    ]
    form = Period(request.GET if "start" in request.GET or "end" in request.GET else {"start": month, "end": today})
    context = {"title": "Revenue", "tab": "revenue", "today": today, "presets": presets, "form": form}
    if form.is_valid():
        first, last = form.cleaned_data["start"], form.cleaned_data["end"]
        rows = sources(datetime.combine(first, time.min, REPORTING_ZONE),
                       datetime.combine(last + timedelta(days=1), time.min, REPORTING_ZONE))
        if request.GET.get("download") == "csv":
            response = StreamingHttpResponse(csv_lines(rows), content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = f'attachment; filename="collections-KE-{first}-{last}.csv"'
            response["Cache-Control"] = "private, no-store"
            return response
        totals, months = summarize(rows)
        context.update(first=first, last=last, totals=totals, months=months)
    issuer = PlatformSettings.objects.filter(pk=1).values("operator_name", "support_email").first()
    return render(request, "admin/revenue.html", {**site.each_context(request), **context, "issuer": issuer},
                  status=400 if form.errors else 200)
