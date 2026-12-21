from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.subscriptions.models import MembershipPlan, MembershipReceipt, Subscription

from .contact import normalize_whatsapp_number
from .models import AgencyCapacityRequest, AgencyRosterEntry, MassageAgency


def active_terms(agency, at):
    return Subscription.objects.filter(
        owner_id=agency.owner_id,
        country_id=agency.city.region.country_id,
        plan__audience=MembershipPlan.Audience.ORGANISATION,
        status=Subscription.Status.ACTIVE,
        starts_at__lte=at,
        ends_at__gt=at,
    )


def roster_limit(agency, at=None):
    if not agency.owner_id:
        return agency.BASE_ROSTER_LIMIT
    terms = active_terms(agency, at or timezone.now())
    return (
        agency.capacity_requests.filter(
            status=AgencyCapacityRequest.Status.PAID, term__in=terms
        )
        .order_by("-requested_limit")
        .values_list("requested_limit", flat=True)
        .first()
        or agency.BASE_ROSTER_LIMIT
    )


def reserved_slots(agency):
    return agency.roster.filter(preview_position__isnull=True).exclude(status=AgencyRosterEntry.Status.REMOVED).count()


def locked_agency(pk):
    return (
        MassageAgency.objects.select_for_update(of=("self",))
        .select_related("city__region__country")
        .get(pk=pk)
    )


def open_capacity_request(agency, at):
    requests = agency.capacity_requests.filter(
        status__in=["requested", "quoted", "accepted"]
    )
    requests.exclude(term=None).exclude(term__in=active_terms(agency, at)).update(
        status="closed"
    )
    return requests.first()


def change_draft_capacity(draft, action, data):
    """The caller locks the onboarding row before changing a private quote."""
    current = draft.capacity_requests.filter(status__in=["requested", "quoted"]).first()
    if action == "request":
        if current:
            if current.requested_limit == data["requested_limit"]:
                return current
            raise ValidationError("Close the existing request to change the roster size.")
        return draft.capacity_requests.create(requested_limit=data["requested_limit"])
    if not current or current.pk != data.get("request_id"):
        raise ValidationError("The request has changed. Refresh to see its status.")
    if action == "quote" and current.status == "requested":
        current.quoted_amount = data["amount"]
        current.currency = draft.agency_city.region.country.currency
        current.status = "quoted"
    elif action == "close":
        current.status = "closed"
    else:
        raise ValidationError("This request can no longer be quoted.")
    current.save()
    return current


@transaction.atomic
def change_capacity(agency_id, action, data):
    agency = locked_agency(agency_id)
    now = timezone.now()
    current = open_capacity_request(agency, now)
    if action == "request":
        if current:
            raise ValidationError(
                "There is already an open request. Close it before requesting a different limit."
            )
        limit = data["requested_limit"]
        if limit <= roster_limit(agency, now):
            raise ValidationError(
                "Request a total greater than your current roster limit."
            )
        return agency.capacity_requests.create(requested_limit=limit)

    if not current or current.pk != data.get("request_id"):
        raise ValidationError(
            "This request is no longer open. Refresh to see its current status."
        )
    if action == "quote" and current.status == "requested":
        term = active_terms(agency, now).order_by("-ends_at", "-pk").first()
        current.term = term
        current.quoted_amount = data["amount"]
        current.currency = agency.city.region.country.currency
        current.status = "quoted"
    elif action == "accept" and current.status == "quoted":
        current.status = "accepted"
    elif action == "confirm" and current.status == "accepted":
        if not current.term_id:
            current.term = active_terms(agency, now).order_by("-ends_at", "-pk").first()
            if not current.term:
                raise ValidationError("Activate the agency membership before confirming extra places.")
        if (
            current.currency != agency.city.region.country.currency
            or data["amount"] != current.quoted_amount
            or data["currency"].upper() != current.currency
        ):
            raise ValidationError(
                "The verified payment must match the accepted amount and currency."
            )
        reference = data["reference"].upper()
        if (
            AgencyCapacityRequest.objects.filter(
                payment_reference__iexact=reference
            ).exists()
            or MembershipReceipt.objects.filter(reference__iexact=reference).exists()
        ):
            raise ValidationError("This payment reference has already been recorded.")
        current.payment_reference = reference
        current.paid_at = now
        current.status = "paid"
    elif action == "close":
        current.status = "closed"
    else:
        raise ValidationError(
            "This action is unavailable for the current request status."
        )
    current.save()
    return current


def agency_phone(agency):
    from apps.accounts.models import ListingOnboarding

    phone = ListingOnboarding.objects.filter(
        owner_id=agency.owner_id, kind="organisation",
        agency_city__region__country_id=agency.city.region.country_id,
    ).values_list("agency_contact_phone", flat=True).first()
    return normalize_whatsapp_number(phone, agency.city.region.country_id) if phone else None


@transaction.atomic
def manage_roster(agency_id, actor, data):
    agency = locked_agency(agency_id)
    if agency.owner_id != actor.pk:
        raise ValidationError("This agency is unavailable.")
    action = data["action"]
    source = data.get("contact_source")
    if action == "instructions":
        if not agency.instructions_requested_at:
            agency.instructions_requested_at = timezone.now()
            agency.save(update_fields=["instructions_requested_at"])
        return
    if source != "agency":
        raise ValidationError("All enquiries go through the agency.")
    if action == "default_contact":
        if not agency_phone(agency):
            raise ValidationError("Save a valid agency number in settings first.")
        agency.default_contact = source
        agency.save(update_fields=["default_contact"])
        return
    if action == "add":
        if reserved_slots(agency) >= roster_limit(agency):
            raise ValidationError("Your roster is full. Request more places or remove an entry.")
        entry = AgencyRosterEntry(agency=agency)
    else:
        entry = agency.roster.select_for_update().filter(
            pk=data["entry_id"], profile__isnull=True, revision=data["revision"]
        ).exclude(status="removed").first()
        if not entry:
            raise ValidationError("This entry changed. Refresh your roster.")
        entry.revision += 1
    if entry.preview_position is None and not data.get("permission"):
        raise ValidationError("Confirm permission before saving.")
    phone = agency_phone(agency)
    if not phone:
        raise ValidationError("Enter a valid contact number for the agency’s country.")
    if agency.roster.filter(
        profile__isnull=True, display_name__iexact=data["display_name"],
    ).exclude(status="removed").exclude(pk=entry.pk).exists():
        raise ValidationError("This roster name is already in use.")
    if entry.pk and (entry.display_name != data["display_name"] or entry.details != data.get("details", entry.details)):
        entry.media.filter(status="approved").update(status="pending")
    entry.details = data.get("details", entry.details)
    entry.display_name = data["display_name"]
    entry.introduction = data.get("introduction", "")
    entry.contact_source = source
    entry.contact_phone = phone
    entry.permission_at = timezone.now() if entry.preview_position is None else None
    entry.age_verified = entry.identity_verified = entry.consent_verified = False
    entry.status = "review"
    entry.save()
    if "services" in data:
        entry.services.set(data["services"])


@transaction.atomic
def invite_escort(agency_id, profile_id):
    from apps.profiles.models import Profile

    agency = locked_agency(agency_id)
    profile = (
        Profile.objects.published()
        .filter(pk=profile_id, city__region__country_id=agency.city.region.country_id)
        .first()
    )
    if profile is None or profile.owner_id == agency.owner_id:
        raise ValidationError(
            "Choose a public escort listing in this agency's country."
        )
    if profile.agency_roster.filter(status="active").exists():
        raise ValidationError("This escort already belongs to an agency.")
    entry = agency.roster.filter(profile=profile).first()
    if entry and entry.status != "removed":
        raise ValidationError(
            "This escort already has an open invitation or roster place."
        )
    if reserved_slots(agency) >= roster_limit(agency):
        raise ValidationError(
            "Your roster is full. Remove an entry or request more places."
        )
    if entry:
        entry.status = "invited"
        entry.save(update_fields=["status"])
        return entry
    return agency.roster.create(profile=profile)


@transaction.atomic
def respond_to_invitation(agency_id, entry_id, actor, action):
    from apps.profiles.models import Profile

    agency = locked_agency(agency_id)
    entry = (
        agency.roster.select_related("profile__city__region")
        .filter(pk=entry_id)
        .first()
    )
    if entry and not entry.profile_id:
        if actor.pk != agency.owner_id or action != "remove" or entry.status == "removed":
            raise ValidationError("This roster entry is unavailable.")
        entry.status = "removed"
        entry.save(update_fields=["status"])
        return entry
    if not entry or actor.pk not in {entry.profile.owner_id, agency.owner_id}:
        raise ValidationError("This roster entry is unavailable.")
    if (
        action == "accept"
        and actor.pk == entry.profile.owner_id
        and entry.status == "invited"
    ):
        profile = Profile.objects.select_for_update().get(pk=entry.profile_id)
        if profile.agency_roster.filter(status="active").exists():
            raise ValidationError("Leave your current agency before joining another.")
        if (
            not entry.profile.city_id
            or entry.profile.city.region.country_id != agency.city.region.country_id
        ):
            raise ValidationError("Your listing must be in the agency's country.")
        if reserved_slots(agency) > roster_limit(agency):
            raise ValidationError(
                "The agency must free a roster place before this invitation can be accepted."
            )
        entry.status = "active"
    elif action == "remove" and entry.status in {"invited", "active"}:
        entry.status = "removed"
    else:
        raise ValidationError(
            "This action is unavailable for the current roster entry."
        )
    entry.save(update_fields=["status"])
    return entry
