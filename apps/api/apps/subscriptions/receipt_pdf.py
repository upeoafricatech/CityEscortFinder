from io import BytesIO
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config.platform_settings import platform_name


def render_receipt(receipt):
    subscription = receipt.subscription
    amount = f"{receipt.currency} {receipt.amount:,.2f}"
    details = [
        ("Payment reference", receipt.reference),
        ("Plan", subscription.plan.name if subscription.plan else "Membership"),
        ("Market", subscription.country.name),
        ("Term", f"{receipt.term_days} days"),
        ("Payment date", timezone.localtime(receipt.paid_at).strftime("%d %B %Y")),
        ("Amount paid", amount),
    ]
    amount_row = len(details) - 1
    if receipt.refunded_at:
        details.extend([
            ("Refund amount", f"{receipt.currency} {receipt.refunded_amount:,.2f}"),
            ("Refund date", timezone.localtime(receipt.refunded_at).strftime("%d %B %Y")),
        ])

    output = BytesIO()
    ink = colors.HexColor("#241320")
    primary = colors.HexColor("#be185d")
    label = ParagraphStyle("label", fontName="Helvetica-Bold", fontSize=10, leading=15, textColor=ink)
    value = ParagraphStyle("value", fontSize=11, leading=15, textColor=ink)
    heading = ParagraphStyle("heading", parent=label, fontSize=28, leading=32)
    brand = ParagraphStyle("brand", parent=label, fontSize=13, textColor=primary)
    table = Table(
        [[Paragraph(name, label), Paragraph(escape(text), value)] for name, text in details],
        colWidths=[140, 355],
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, amount_row), (-1, amount_row), colors.HexColor("#fff5f9")),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#eddfe5")),
        ("TOPPADDING", (0, 0), (-1, -1), 13),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 13),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    issuer = platform_name()
    document = SimpleDocTemplate(
        output, pagesize=A4, title=f"{issuer} membership receipt",
        leftMargin=44, rightMargin=44, topMargin=54, bottomMargin=44,
    )
    document.build([
        Paragraph(escape(issuer), brand), Spacer(1, 15),
        Paragraph("Membership receipt", heading), Spacer(1, 23), table,
    ])
    output.seek(0)
    return output
