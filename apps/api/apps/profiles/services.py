import unicodedata

from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import ListingService


def available_services(user):
    return ListingService.objects.filter(
        Q(active=True) | Q(submitted_by=user) | Q(profiles__owner=user)
    ).distinct()


class ListingServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ListingService
        fields = ["id", "name", "active"]
        read_only_fields = ["id", "active"]

    def validate_name(self, value):
        name = " ".join(unicodedata.normalize("NFC", value).split())
        if (
            len(name) < 2
            or not any(char.isalpha() for char in name)
            or any(
                not (
                    char.isalnum()
                    or unicodedata.category(char).startswith("M")
                    or char in " /&().-'’+"
                )
                for char in name
            )
        ):
            raise ValidationError(
                "Enter a short service name without contact or pricing details."
            )
        return name


class ListingServiceCatalog(generics.ListCreateAPIView):
    serializer_class = ListingServiceSerializer
    throttle_scope = "listing_service"

    def get_queryset(self):
        return available_services(self.request.user)

    @extend_schema(
        responses={200: ListingServiceSerializer, 201: ListingServiceSerializer}
    )
    def post(self, request, *args, **kwargs):
        if not request.user.email_verified_at:
            raise PermissionDenied("Confirm your email before suggesting a service.")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        name = serializer.validated_data["name"]
        service, created = ListingService.objects.get_or_create(
            name__iexact=name, defaults={"name": name, "submitted_by": request.user}
        )
        if not service.active and service.submitted_by_id != request.user.pk:
            raise ValidationError({"name": "This service is awaiting catalog review."})
        return Response(
            self.get_serializer(service).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
