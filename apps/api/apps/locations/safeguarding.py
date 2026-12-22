"""Public reports never authorize a takedown. Owner withdrawal is session scoped."""
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import ListingOnboarding, User
from apps.profiles.models import ContentReport, Profile
from apps.profiles.scanning import cleared
from apps.profiles.views import ReportSerializer

from .agencies import PublicAgencyRosterSerializer
from .models import AgencyPhoto, AgencyRosterMedia, MassageAgency


@method_decorator(csrf_protect, name="dispatch")
class SafetyRequest(generics.GenericAPIView):
    serializer_class = ReportSerializer
    permission_classes = [AllowAny]
    throttle_scope = "report"

    @extend_schema(responses={201: None})
    def post(self, request):
        form = self.get_serializer(data=request.data)
        form.is_valid(raise_exception=True)
        if not form.validated_data.get("details") or form.validated_data.get("media_id"):
            raise serializers.ValidationError({"details": "Include the listing name or link and what happened."})
        form.save(scope="request")
        return Response(status=201)


class AgencyReportSerializer(ReportSerializer):
    person_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)

    class Meta(ReportSerializer.Meta):
        fields = [*ReportSerializer.Meta.fields, "person_id"]


class AgencyReport(SafetyRequest):
    serializer_class = AgencyReportSerializer

    @extend_schema(responses={201: None})
    def post(self, request, pk):
        agency = get_object_or_404(MassageAgency.published(), pk=pk)
        form = self.get_serializer(data=request.data)
        form.is_valid(raise_exception=True)
        person = form.validated_data.get("person_id")
        media = form.validated_data.get("media_id")
        if person and person not in {entry.pk for entry in PublicAgencyRosterSerializer().managed(agency)}:
            raise serializers.ValidationError({"person_id": "Select a public member of this agency."})
        if media:
            files = AgencyRosterMedia.objects.filter(entry_id=person) if person else AgencyPhoto.objects.filter(agency=agency)
            get_object_or_404(cleared(files).only("pk"), pk=media, status="approved")
        form.save(agency=agency, scope="media" if media else "person" if person else "agency")
        return Response(status=201)


class WithdrawalSerializer(serializers.Serializer):
    scope = serializers.ChoiceField(choices=["profile", "agency"])


@method_decorator(csrf_protect, name="dispatch")
class WithdrawConsent(generics.GenericAPIView):
    serializer_class = WithdrawalSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={204: None})
    @transaction.atomic
    def post(self, request):
        form = self.get_serializer(data=request.data)
        form.is_valid(raise_exception=True)
        scope = form.validated_data["scope"]
        owner = get_object_or_404(User.objects.select_for_update(), pk=request.user.pk)
        if scope == "agency":
            ListingOnboarding.objects.filter(owner=owner).update(agency_consent=False)
            listing = get_object_or_404(MassageAgency.objects.select_for_update(), owner=owner)
        else:
            listing = get_object_or_404(Profile.objects.select_for_update(), owner=owner)
        if listing.publication_consent:
            listing.publication_consent = False
            listing.save(update_fields=["publication_consent", "updated_at"] if scope == "profile" else ["publication_consent"])
            ContentReport.objects.create(
                scope=scope, **{scope: listing}, reason=ContentReport.Reason.WITHDRAW,
                details="Account holder withdrew publication consent. Listing hidden immediately.",
                status=ContentReport.Status.RESOLVED,
            )
        return Response(status=204)
