from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.response import Response

from apps.accounts.models import PlatformSettings
from apps.profiles.models import ListingService, Profile

from .agencies import current_checks
from .agency_workflows import (
    active_terms,
    agency_phone,
    change_capacity,
    invite_escort,
    manage_roster,
    respond_to_invitation,
    roster_limit,
)
from .local_preview import enabled as local_preview_enabled
from .models import AgencyRosterEntry, AgencyRosterMedia, MassageAgency


class CapacitySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    requested_limit = serializers.IntegerField()
    status = serializers.SerializerMethodField()
    quoted_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, allow_null=True
    )
    currency = serializers.CharField()
    term_end = serializers.DateTimeField(
        source="term.ends_at", allow_null=True, default=None
    )

    def get_status(self, capacity) -> str:
        if (
            capacity.status in {"quoted", "accepted"}
            and capacity.term_id
            and not active_terms(capacity.agency, timezone.now())
            .filter(pk=capacity.term_id)
            .exists()
        ):
            return "closed"
        return capacity.status


class MemberDetailsSerializer(serializers.Serializer):
    gender = serializers.ChoiceField(choices=Profile.Gender.choices, allow_blank=True, required=False)
    declared_age = serializers.IntegerField(min_value=18, max_value=120, allow_null=True, required=False)
    show_age = serializers.BooleanField(default=False)
    languages = serializers.ListField(child=serializers.CharField(max_length=40), max_length=8, required=False)
    interests = serializers.ListField(child=serializers.CharField(max_length=45), max_length=12, required=False)
    availability = serializers.ListField(
        child=serializers.ChoiceField(choices=["weekdays", "weekends", "evenings", "flexible"]),
        max_length=4, required=False,
    )
    meeting_preferences = serializers.ListField(
        child=serializers.ChoiceField(choices=["incall", "outcall"]), max_length=2, required=False,
    )


class AgencyActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=["presentation", "request", "accept", "close", "invite", "join", "remove", "add", "edit", "default_contact", "instructions"]
    )
    requested_limit = serializers.IntegerField(
        min_value=11, max_value=32767, required=False
    )
    request_id = serializers.IntegerField(min_value=1, required=False)
    profile_id = serializers.UUIDField(required=False)
    entry_id = serializers.IntegerField(min_value=1, required=False)
    revision = serializers.IntegerField(min_value=1, required=False)
    display_name = serializers.CharField(max_length=80, required=False)
    details = MemberDetailsSerializer(required=False)
    services = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(queryset=ListingService.objects.filter(active=True)),
        max_length=100, required=False,
    )
    introduction = serializers.CharField(max_length=1500, allow_blank=True, required=False)
    contact_phone = serializers.CharField(max_length=24, allow_blank=True, required=False)
    contact_source = serializers.ChoiceField(choices=["agency"], required=False)
    permission = serializers.BooleanField(required=False)

    opening_hours = serializers.CharField(max_length=280, allow_blank=True, required=False)
    amenities = serializers.ListField(child=serializers.ChoiceField(choices=MassageAgency.AMENITIES),
                                     max_length=len(MassageAgency.AMENITIES), required=False)
    show_calls = serializers.BooleanField(required=False)
    show_whatsapp = serializers.BooleanField(required=False)

    def validate(self, attrs):
        action = attrs["action"]
        if action == "presentation":
            if not {"opening_hours", "amenities", "show_calls", "show_whatsapp"} <= attrs.keys():
                raise serializers.ValidationError("Send all agency details.")
            attrs["amenities"] = list(dict.fromkeys(attrs["amenities"]))
            return attrs
        if action == "instructions":
            return attrs
        if action in {"add", "edit"}:
            attrs["contact_source"] = attrs.get("contact_source", "agency")
            if not attrs.get("display_name") or (action == "add" and not attrs.get("permission")):
                raise serializers.ValidationError("Enter a name and confirm permission.")
            if action == "edit" and not (attrs.get("entry_id") and attrs.get("revision")):
                raise serializers.ValidationError("Refresh your roster before editing.")
            return attrs
        required = {
            "default_contact": "contact_source",
            "request": "requested_limit",
            "accept": "request_id",
            "close": "request_id",
            "invite": "profile_id",
            "join": "entry_id",
            "remove": "entry_id",
        }[attrs["action"]]
        if required not in attrs:
            raise serializers.ValidationError({required: "This field is required."})
        return attrs


class AgencyWorkspace(generics.GenericAPIView):
    serializer_class = AgencyActionSerializer

    def get(self, request):
        agency = (
            MassageAgency.objects.select_related("city__region")
            .filter(owner=request.user)
            .first()
        )
        invitations = (
            AgencyRosterEntry.objects.exclude(status="removed")
            .filter(
                profile__owner=request.user,
            )
            .select_related("agency")
            .values("id", "agency__name", "status")
        )
        details = None
        if agency:
            capacity = agency.capacity_requests.select_related("term").first()
            phone = agency_phone(agency)
            details = {
                "account_email": request.user.email,
                "email_confirmed": bool(request.user.email_verified_at),
                "confirmed": bool(request.user.email_verified_at and request.user.adult_policy_acknowledged_at),
                **PlatformSettings.upload_policy(agency=True),
                "id": agency.pk,
                "name": agency.name,
                "description": agency.description,
                "local_media": local_preview_enabled() and agency.pk == 1 and agency.name == "Bang Spot",
                "location": agency.area.name if agency.area_id else "",
                "approved": agency.approved,
                "consent": agency.publication_consent,
                "live": MassageAgency.published().filter(pk=agency.pk).exists(),
                "limit": roster_limit(agency),
                "city": agency.city.name,
                "country": agency.city.region.country_id,
                "membership_end": active_terms(agency, timezone.now()).order_by("-ends_at").values_list("ends_at", flat=True).first(),
                "contact_phone": phone,
                "default_contact": "agency",
                "opening_hours": agency.opening_hours,
                "amenities": agency.amenities,
                "amenity_options": agency.AMENITIES,
                "show_calls": agency.show_calls,
                "show_whatsapp": agency.show_whatsapp,
                "gallery": list(agency.gallery.values("id", "status", "cover", "illustrated")),
                "instructions_requested": bool(agency.instructions_requested_at),
                "entries": [
                    {
                        "id": row.pk, "profile__display_name": row.profile.display_name if row.profile_id else None,
                        "status": row.status, "preview_position": row.preview_position, "display_name": row.display_name, "introduction": row.introduction,
                        "contact_source": "agency", "contact_phone": phone or "", "revision": row.revision,
                        "details": row.details, "age_verified": row.age_verified and current_checks(row),
                        "identity_verified": row.identity_verified and current_checks(row),
                        "main_photo": next((file.pk for file in row.files if file.kind == "main"
                                            and file.status != "rejected"
                                            and (row.preview_position is None or file.status == "approved")), None),
                        "media_pending": sum(file.status == "pending" for file in row.files),
                        "media_rejected": sum(file.status == "rejected" for file in row.files),
                        "services": [service.pk for service in row.services.all() if service.active],
                    }
                    for row in agency.roster.exclude(status="removed").select_related("profile", "verification").prefetch_related(
                        "services", Prefetch("media", queryset=AgencyRosterMedia.objects.only(
                            "id", "entry_id", "kind", "status"
                        ), to_attr="files"),
                    )
                ],
                "capacity": CapacitySerializer(capacity).data if capacity else None,
            }
        return Response({"agency": details, "invitations": invitations})

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        action = data["action"]
        try:
            with transaction.atomic():
                if action in {"join", "remove"}:
                    entry = get_object_or_404(AgencyRosterEntry, pk=data["entry_id"])
                    respond_to_invitation(
                        entry.agency_id,
                        entry.pk,
                        request.user,
                        "accept" if action == "join" else action,
                    )
                else:
                    agency = get_object_or_404(MassageAgency, owner=request.user)
                    if action == "presentation":
                        agency = get_object_or_404(MassageAgency.objects.select_for_update(), owner=request.user)
                        if (data["show_calls"] or data["show_whatsapp"]) and not agency_phone(agency):
                            raise serializers.ValidationError("Save an agency phone number before sharing it.")
                        if (agency.opening_hours != data["opening_hours"] or agency.amenities != data["amenities"]
                                or (data["show_calls"] and not agency.show_calls)
                                or (data["show_whatsapp"] and not agency.show_whatsapp)):
                            agency.approved = False
                        fields = ["opening_hours", "amenities", "show_calls", "show_whatsapp"]
                        for field in fields:
                            setattr(agency, field, data[field])
                        agency.save(update_fields=[*fields, "approved"])
                    elif action in {"add", "edit", "default_contact", "instructions"}:
                        manage_roster(agency.pk, request.user, data)
                    elif action == "invite":
                        invite_escort(agency.pk, data["profile_id"])
                    else:
                        change_capacity(agency.pk, action, data)
        except IntegrityError as error:
            raise serializers.ValidationError(
                "The record changed while saving. Refresh and try again."
            ) from error
        return self.get(request)
