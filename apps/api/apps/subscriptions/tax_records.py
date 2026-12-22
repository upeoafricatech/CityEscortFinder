"""Private matching of settled cash to externally issued documents."""
from django import forms
from django.contrib import messages
from django.contrib.admin.models import CHANGE, LogEntry
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404, redirect, render

from apps.locations.models import AgencyCapacityRequest

from .models import MembershipReceipt, TaxDocumentLink
from .receipt_image import with_method


def confirmed_receipts():
    return MembershipReceipt.objects.exclude(reference__istartswith="DARAJA-SBX-")


def capacity_payments():
    return AgencyCapacityRequest.objects.filter(
        status="paid", paid_at__isnull=False, quoted_amount__gt=0, payment_reference__isnull=False,
    ).exclude(payment_reference__istartswith="DARAJA-SBX-").exclude(payment_reference="")


class DocumentForm(forms.Form):
    payment = forms.IntegerField(min_value=1, max_value=2**63 - 1)
    number = forms.RegexField(r"^[A-Za-z0-9][A-Za-z0-9./_-]{0,79}\Z")
    previous = forms.CharField(required=False, max_length=80)
    verified = forms.BooleanField()


@transaction.atomic
def match(request, payments, field, kind, data):
    payment = get_object_or_404(payments.select_for_update(), pk=data["payment"])
    source = {field: payment}
    if kind == "credit" and not TaxDocumentLink.objects.filter(**source, kind="invoice").exists():
        messages.error(request, "Link the original invoice first.")
        return
    link = TaxDocumentLink.objects.filter(**source, kind=kind).first()
    if data["previous"] != (link.number if link else ""):
        messages.error(request, "Another change was saved. Review the current number first.")
        return
    link, _ = TaxDocumentLink.objects.update_or_create(
        **source, kind=kind, defaults={"number": data["number"].upper(), "recorded_by": request.user},
    )
    LogEntry.objects.log_actions(
        user_id=request.user.pk, queryset=[link], action_flag=CHANGE,
        change_message=f"Matched external {kind} to {field} {payment.pk}.",
    )
    messages.success(request, "Document reference saved.")


def register(request, site):
    section = request.GET.get("source", "membership")
    if section not in {"membership", "capacity", "refund"}:
        section = "membership"
    capacity, credit = section == "capacity", section == "refund"
    field, kind = ("capacity" if capacity else "receipt"), ("credit" if credit else "invoice")
    payments = capacity_payments() if capacity else confirmed_receipts()
    if credit:
        payments = payments.filter(refunded_amount__gt=0, refunded_at__isnull=False)
    if request.method == "POST":
        form = DocumentForm(request.POST)
        if form.is_valid():
            try:
                match(request, payments, field, kind, form.cleaned_data)
            except IntegrityError:
                messages.error(request, "Reference already linked or record changed. Check both records.")
        else:
            messages.error(request, "Verify the document and enter a valid reference, up to 80 characters.")
        return redirect(request.get_full_path())

    links = TaxDocumentLink.objects.filter(**{field: OuterRef("pk")}, kind=kind)
    rows = payments.annotate(document=Subquery(links.values("number")[:1]))
    if not capacity:
        rows = with_method(rows)
    pending = rows.filter(document__isnull=True).count()
    if request.GET.get("pending"):
        rows = rows.filter(document__isnull=True)
    query = request.GET.get("q", "").strip()[:120]
    if query:
        key = "payment_reference" if capacity else "reference"
        rows = rows.filter(Q(**{key+"__icontains": query}) | Q(document__icontains=query))
    rows = rows.order_by("-refunded_at" if credit else "-paid_at", "-pk")
    return render(request, "admin/tax_records.html", {
        **site.each_context(request), "title": "eTIMS records", "tab": "documents",
        "source": section, "pending": pending, "q": query, "credit": credit, "capacity": capacity,
        "rows": Paginator(rows, 25).get_page(request.GET.get("page")),
    })
