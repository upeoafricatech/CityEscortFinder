from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

import reportlab
from django.db.models import Case, CharField, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce
from django.http import FileResponse
from PIL import Image, ImageDraw, ImageFont
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel

from config.platform_settings import platform_name

from .models import OfflinePaymentSubmission


def with_method(queryset):
    matched = OfflinePaymentSubmission.with_receipt_status().filter(
        confirmed=True, rejected_at__isnull=True, reference=OuterRef("reference"),
        owner_id=OuterRef("subscription__owner_id"),
    ).annotate(label=Case(
        When(~Q(absa_account=""), then=Value("Absa transfer")),
        When(offline_instructions="", paybill_account="", then=Value("M-Pesa Till")),
        When(offline_instructions="", then=Value("Bank PayBill")),
        default=Value("Offline"),
    ))
    return queryset.annotate(payment_method=Case(
        When(recorded_method__isnull=False, then="recorded_method"),
        When(darajasandboxpayment__is_sandbox=True, then=Value("M-Pesa Express (test)")),
        When(darajasandboxpayment__is_sandbox=False, then=Value("M-Pesa Express")),
        default=Coalesce(Subquery(matched.values("label")[:1]), Value("Not recorded")),
        output_field=CharField(),
    ))


def stamp(dt):
    return dt.astimezone(ZoneInfo("Africa/Nairobi")).strftime("%d %b %Y  %H:%M EAT")


def render_receipt(receipt):
    sub = receipt.subscription
    test = receipt.reference.startswith("DARAJA-SBX-") or receipt.payment_method.endswith("(test)")
    status = "TEST PAYMENT" if test else "PAID"
    if receipt.refunded_at:
        status = "REFUNDED" if receipt.refunded_amount == receipt.amount else "PARTIAL REFUND"
        if test:
            status = "TEST / " + status
    ink, muted, plum = "#1e0021", "#574f61", "#74328b"
    accent = "#a02b46" if test or receipt.refunded_at else "#00694f"
    code = f"R-{receipt.pk:08d}"
    fonts = Path(reportlab.__file__).parent / "fonts"
    regular = ImageFont.truetype(str(fonts / "Vera.ttf"), 27)
    bold = ImageFont.truetype(str(fonts / "VeraBd.ttf"), 27)
    title = ImageFont.truetype(str(fonts / "VeraBd.ttf"), 39)
    image = Image.new("RGB", (800, 3600), "white")
    draw = ImageDraw.Draw(image)
    y = 52

    def line(text, font=bold, color=ink, center=False):
        nonlocal y
        chunk = ""
        for ch in " ".join(str(text).split()) + "\n":
            if ch == "\n" or font.getlength(chunk + ch) > (704 if center else 474):
                draw.text((400 if center else 752, y), chunk, font=font, fill=color,
                          anchor="mt" if center else "rt")
                y += font.size + 14
                chunk = ""
            chunk += ch

    def rule():
        nonlocal y
        y += 12
        for x in range(48, 750, 19):
            draw.line((x, y, x + 10, y), fill="#a39ca8", width=2)
        y += 33

    def row(label, value):
        nonlocal y
        draw.text((48, y), label, font=regular, fill=muted, anchor="lt")
        line(value)
        y += 11

    line(platform_name(), title, plum, True)
    y += 9
    line("MEMBERSHIP RECEIPT", regular, muted, True)
    if receipt.issuer_name:
        line(receipt.issuer_name, bold, ink, True)
    if receipt.issuer_email:
        line(receipt.issuer_email, regular, muted, True)
    rule()
    line(status, bold, accent, True)
    line(f"{receipt.currency} {receipt.amount:,.2f}", title, ink, True)
    rule()
    row("Receipt", code)
    row("Paid on", stamp(receipt.paid_at))
    row("Method", receipt.payment_method)
    row("Reference", receipt.reference)
    rule()
    row("Plan", receipt.issued_plan or (sub.plan.name if sub.plan else "Membership"))
    row("Term", f"{receipt.term_days} days")
    row("Market", sub.country.name)
    if receipt.refunded_at:
        rule()
        row("Refunded on", stamp(receipt.refunded_at))
        row("Refund", f"{receipt.currency} {receipt.refunded_amount:,.2f}")
        row("Net paid", f"{receipt.currency} {receipt.amount - receipt.refunded_amount:,.2f}")
    rule()
    line("Payment acknowledgement only", regular, muted, True)
    line("Not an eTIMS tax invoice", bold, ink, True)
    y += 15
    qr = QRCode(2, QRErrorCorrectLevel.M)
    qr.addData("RECEIPT " + code)
    qr.make()
    y += 16
    for i, modules in enumerate(qr.modules):
        for j, dark in enumerate(modules):
            if dark:
                x, top = 275 + j * 10, y + i * 10
                draw.rectangle((x, top, x + 9, top + 9), fill=ink)
    y += 295
    line("Scan for receipt ID", regular, muted, True)
    out = BytesIO()
    image.crop((0, 0, 800, y + 32)).save(out, "PNG")
    out.seek(0)
    return out


def receipt_response(receipt):
    response = FileResponse(render_receipt(receipt), content_type="image/png",
                            filename=f"membership-receipt-{receipt.pk}.png")
    response["Cache-Control"] = "private, no-store"
    return response
