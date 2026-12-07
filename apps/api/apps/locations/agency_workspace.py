from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.response import Response

from .agency_workflows import (
    active_terms,
    change_capacity,
    invite_escort,
    respond_to_invitation,
    roster_limit,
)
from .models import AgencyRosterEntry, MassageAgency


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
            and not active_terms(capacity.agency, timezone.now())
            .filter(pk=capacity.term_id)
            .exists()
        ):
            return "closed"
        return capacity.status


class AgencyActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=["request", "accept", "close", "invite", "join", "remove"]
    )
    requested_limit = serializers.IntegerField(
        min_value=11, max_value=32767, required=False
    )
    request_id = serializers.IntegerField(min_value=1, required=False)
    profile_id = serializers.UUIDField(required=False)
    entry_id = serializers.IntegerField(min_value=1, required=False)

    def validate(self, attrs):
        required = {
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
            details = {
                "id": agency.pk,
                "name": agency.name,
                "approved": agency.approved,
                "consent": agency.publication_consent,
                "live": MassageAgency.published().filter(pk=agency.pk).exists(),
                "limit": roster_limit(agency),
                "entries": agency.roster.exclude(status="removed").values(
                    "id", "profile__display_name", "status"
                ),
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
                    if action == "invite":
                        invite_escort(agency.pk, data["profile_id"])
                    else:
                        change_capacity(agency.pk, action, data)
        except IntegrityError as error:
            raise serializers.ValidationError(
                "The record changed while saving. Refresh and try again."
            ) from error
        return self.get(request)
