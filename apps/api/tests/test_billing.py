from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.locations.models import Country
from apps.subscriptions.models import MembershipPlan, MembershipReceipt, Subscription


@pytest.mark.django_db
def test_member_billing_keeps_receipts_and_preferences_private(client):
    users = get_user_model()
    member = users.objects.create_user("member@example.test")
    other = users.objects.create_user("other@example.test")
    country = Country.objects.create(code="XZ", name="Test market", currency="KES")
    plan = MembershipPlan.objects.create(slug="billing-fixture", name="VIP")
    now = timezone.now()
    for owner, reference in ((member, "MEMBER-001"), (other, "OTHER-001")):
        term = Subscription.objects.create(
            owner=owner, country=country, plan=plan, status=Subscription.Status.ACTIVE,
            starts_at=now, ends_at=now + timedelta(days=7),
        )
        MembershipReceipt.objects.create(
            subscription=term, reference=reference, amount=500, term_days=7,
        )

    preferences = "/api/v1/billing/me/preferences/"
    receipts = "/api/v1/billing/me/receipts/"
    assert client.get(preferences).status_code == 403
    assert client.get(receipts).status_code == 403
    client.force_login(member)
    assert client.get(preferences).json() == {"billing_name": "", "receipt_email": ""}
    assert client.put(preferences, {"receipt_email": "invalid"}, content_type="application/json").status_code == 400
    saved = {"billing_name": "Billing name", "receipt_email": "receipts@example.test"}
    assert client.put(preferences, saved, content_type="application/json").json() == saved
    assert client.get(preferences).json() == saved
    response = client.get(receipts)
    assert response["Cache-Control"] == "private, no-store"
    [receipt] = response.json()["results"]
    assert (receipt["reference"], receipt["plan"], receipt["currency"], receipt["term_days"]) == (
        "MEMBER-001", "VIP", "KES", 7,
    )
    pdf_url = f"{receipts}{receipt['id']}/pdf/"
    pdf = client.get(pdf_url)
    assert pdf["Content-Type"] == "application/pdf"
    assert pdf["Cache-Control"] == "private, no-store"
    assert pdf["Content-Disposition"].startswith("attachment;")
    assert b"".join(pdf.streaming_content).startswith(b"%PDF-")
    client.force_login(other)
    assert client.get(preferences).json() == {"billing_name": "", "receipt_email": ""}
    assert [row["reference"] for row in client.get(receipts).json()["results"]] == ["OTHER-001"]
    assert client.get(pdf_url).status_code == 404
