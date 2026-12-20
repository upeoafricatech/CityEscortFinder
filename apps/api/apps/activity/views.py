from datetime import datetime, time
from uuid import UUID

from django import forms
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db.models import CharField, Q, Value
from django.db.models.functions import Cast, Lower, Replace
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe

from apps.profiles.models import Profile

from .models import ActivityEvent

ACTIONS = {"create": "Created", "update": "Updated", "delete": "Deleted", "failed": "Failed request",
           "request": "Request", "view": "Viewed"}
SOURCES = {"staff": "Staff", "member": "Member", "visitor": "Visitor", "system": "System"}
OPERATION_LABELS = {
    "my-mpesa-till": "M-Pesa checkout", "my-membership-receipts": "Billing receipts",
    "my-membership-receipt-png": "Receipt download", "admin:profile-hold": "Manage listing",
    "profile-draft": "Listing draft", "admin:activity-log": "Activity logs",
}
PAGE_SIZE = 50


class EventFilters(forms.Form):
    q = forms.CharField(max_length=128, required=False, label="Search",
                        widget=forms.TextInput(attrs={"type": "search", "placeholder": "Email, listing name or ID"}))
    action = forms.ChoiceField(required=False, choices=[("", "Changes and requests"), ("all", "All activity"), *ACTIONS.items()])
    source = forms.ChoiceField(required=False, choices=[("", "All actors"), *SOURCES.items()])
    start = forms.DateField(required=False, label="From", widget=forms.DateInput(attrs={"type": "date"}))
    end = forms.DateField(required=False, label="Through", widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self):
        data = super().clean()
        if data.get("start") and data.get("end") and data["start"] > data["end"]:
            self.add_error("end", "Choose an end date on or after the start.")
        return data


def search_events(events, term):
    if "@" in term:
        accounts = get_user_model().objects.alias(address=Lower("email")).filter(address=term.lower()).annotate(
            audit_key=Replace(Cast("pk", CharField()), Value("-"), Value("")),
        ).values("audit_key")
        return events.filter(Q(actor_key__in=accounts) | Q(subject_key__in=accounts))
    try:
        identifier = UUID(term)
    except ValueError:
        identifier = None
    if identifier:
        return events.filter(Q(actor_key=identifier.hex) | Q(subject_key=identifier.hex) | Q(record_key=identifier.hex)
                             | Q(record_key=str(identifier)) | Q(request_key=str(identifier)))
    if term.isdecimal():
        return events.filter(record_key=term)
    owners = Profile.objects.filter(display_name__istartswith=term).values("owner_id")
    accounts = get_user_model().objects.filter(Q(email__istartswith=term) | Q(pk__in=owners)).annotate(
        audit_key=Replace(Cast("pk", CharField()), Value("-"), Value("")),
    ).values("audit_key")
    return events.filter(Q(record_key=term) | Q(resource__icontains=term) | Q(operation__icontains=term)
                         | Q(actor_key__in=accounts) | Q(subject_key__in=accounts))


@require_safe
def activity_log(request, site):
    form = EventFilters(request.GET)
    events = ActivityEvent.objects.all()
    if form.is_valid():
        data = form.cleaned_data
        if data["q"]:
            events = search_events(events, data["q"])
        if data["action"] and data["action"] != "all":
            events = events.filter(action=data["action"])
        elif not data["action"]:
            events = events.exclude(action="view")
        if data["source"]:
            events = events.filter(source=data["source"])
        if data["start"]:
            events = events.filter(occurred_at__gte=datetime.combine(data["start"], time.min, timezone.get_current_timezone()))
        if data["end"]:
            events = events.filter(occurred_at__lte=datetime.combine(data["end"], time.max, timezone.get_current_timezone()))
    else:
        events = events.none()

    # Seek pagination keeps deep investigations independent of the total log size.
    cursor = request.GET.get("before", "")
    after = request.GET.get("after", "")
    if cursor.isascii() and cursor.isdigit() and len(cursor) <= 18:
        events = events.filter(id__lt=int(cursor))
    elif after.isascii() and after.isdigit() and len(after) <= 18:
        events = events.filter(id__gt=int(after)).order_by("id")
    else:
        cursor = after = ""
    rows = list(events[:PAGE_SIZE + 1])
    more = len(rows) > PAGE_SIZE
    rows = rows[:PAGE_SIZE]
    if after and not cursor:
        rows.reverse()
    keys = {key for row in rows for key in (row.actor_key, row.subject_key) if key}
    emails = {user.pk.hex: user.email for user in get_user_model().objects.filter(pk__in=keys).only("pk", "email")}
    for row in rows:
        row.actor = emails.get(row.actor_key) or (row.actor_key if row.actor_key else SOURCES.get(row.source))
        row.subject = emails.get(row.subject_key, row.subject_key)
        row.action_label = ACTIONS.get(row.action, row.action)
        row.source_label = SOURCES.get(row.source, row.source)
        row.label = OPERATION_LABELS.get(row.resource) or row.resource.replace("admin:", "").replace("-", " ").replace("_", " ").capitalize()
        if "." in row.resource:
            try:
                row.label = str(apps.get_model(row.resource)._meta.verbose_name).capitalize()
            except (ValueError, LookupError):
                pass
        if row.fields:
            row.field_names = row.fields.replace("_", " ")
    params = request.GET.copy()
    params.pop("before", None)
    params.pop("after", None)

    def link(param, value):
        return "?" + params.urlencode() + "&" + f"{param}={value}"

    return render(request, "admin/activity_log.html", {
        **site.each_context(request), "title": "Activity logs", "form": form, "events": rows,
        "newer": link("after", rows[0].pk) if rows and (cursor or (after and more)) else "",
        "older": link("before", rows[-1].pk) if rows and (after or more) else "",
        "filtered": any(form.data.get(key) for key in form.fields) or bool(cursor or after),
    })
