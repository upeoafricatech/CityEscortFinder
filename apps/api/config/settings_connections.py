import json
from http.client import HTTPException, HTTPSConnection

from django.conf import settings


def check_connection(section, record):
    if section == "messaging":
        token = settings.WHATSAPP_ACCESS_TOKEN
        if not token or not record.whatsapp_phone_id:
            return "Save a phone number ID and configure WHATSAPP_ACCESS_TOKEN on the server first."
        host = "graph.facebook.com"
        path = f"/v27.0/{record.whatsapp_phone_id}/whatsapp_business_profile?fields=about"
        payload = None
    else:
        token = settings.GA_REPORT_ACCESS_TOKEN
        if not token or not record.analytics_property:
            return "Save a property ID and supply a current Google Analytics read-only OAuth access token on the server."
        host = "analyticsdata.googleapis.com"
        path = f"/v1beta/properties/{record.analytics_property}:runReport"
        payload = json.dumps({"dateRanges": [{"startDate": "7daysAgo", "endDate": "yesterday"}],
                              "metrics": [{"name": "activeUsers"}, {"name": "sessions"}]})
    connection = HTTPSConnection(host, timeout=6)
    try:
        connection.request("POST" if payload else "GET", path, body=payload,
                           headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            return f"Provider returned HTTP {response.status}. Check the saved ID, token expiry and provider permissions."
        data = json.loads(response.read(65536))
        if section == "messaging":
            return "WhatsApp business profile verified." if data.get("data") else "No business profile returned."
        rows = data.get("rows", [])
        if not rows:
            return "No traffic recorded for the previous seven complete days."
        users, sessions = [int(metric["value"]) for metric in rows[0]["metricValues"]]
        return f"Previous seven complete days · {users:,} active users · {sessions:,} sessions"
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        return "The provider report could not be read. Try again."
    finally:
        connection.close()
