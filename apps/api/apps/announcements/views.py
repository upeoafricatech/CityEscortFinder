from django.utils.cache import add_never_cache_headers
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_field
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, IsAuthenticated

from .models import Announcement


class AnnouncementSerializer(serializers.ModelSerializer):
    link = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = ["id", "title", "message", "link", "link_label", "created_at"]

    @extend_schema_field(serializers.CharField())
    def get_link(self, announcement):
        if announcement.link.startswith(("https://", "http://")):
            return announcement.link
        return ""


class AnnouncementList(generics.ListAPIView):
    serializer_class = AnnouncementSerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.query_params.get("audience") == "dashboard":
            return [IsAuthenticated()]
        return [AllowAny()]

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="audience",
                type=str,
                enum=["site", "dashboard"],
                required=True,
            )
        ]
    )
    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        add_never_cache_headers(response)
        return response

    def get_queryset(self):
        audience = self.request.query_params.get("audience")
        if audience == "site":
            placement = {"show_on_site": True}
        elif audience == "dashboard":
            placement = {"show_on_dashboards": True}
        else:
            return Announcement.objects.none()
        return Announcement.objects.filter(published=True, **placement)[:20]
