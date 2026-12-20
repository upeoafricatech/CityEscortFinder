from datetime import timedelta
from heapq import merge
from itertools import islice

from django.db import models
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_field
from rest_framework import generics, serializers
from rest_framework.exceptions import NotFound
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.subscriptions.models import BillingConfiguration, PaymentNotice
from apps.subscriptions.reminders import payment_link, unpaid

from .models import Announcement, AnnouncementRead, ListingExpiryNotice


def dashboard_announcements(owner):
    return Announcement.objects.filter(published=True, show_on_dashboards=True).exclude(created_by=owner)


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
            return Announcement.objects.filter(published=True, show_on_site=True)[:20]
        if audience != "dashboard":
            return Announcement.objects.none()
        return dashboard_announcements(self.request.user)[:20]


class DashboardNoticeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    kind = serializers.ChoiceField(choices=["announcement", "renewal", "payment"])
    title = serializers.CharField()
    message = serializers.CharField()
    link = serializers.CharField()
    link_label = serializers.CharField()
    created_at = serializers.DateTimeField()
    read = serializers.BooleanField()
    support = serializers.CharField(required=False)
    whatsapp = serializers.CharField(required=False)


class DashboardInboxSerializer(serializers.Serializer):
    results = DashboardNoticeSerializer(many=True)
    unread = serializers.IntegerField()
    has_more = serializers.BooleanField()


class DashboardNoticeWindow(LimitOffsetPagination):
    default_limit = 12
    max_limit = 30


class DashboardInbox(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = DashboardInboxSerializer
    pagination_class = DashboardNoticeWindow

    @extend_schema(parameters=[
        OpenApiParameter("limit", int, required=False),
        OpenApiParameter("offset", int, required=False),
    ])
    def get(self, request):
        limit = self.paginator.get_limit(request)
        offset = self.paginator.get_offset(request)
        stop = offset + limit + 1
        reads = AnnouncementRead.objects.filter(owner=request.user, announcement_id=OuterRef("pk"))
        announcements = dashboard_announcements(request.user).annotate(read=Exists(reads))
        reminders = ListingExpiryNotice.objects.filter(profile__owner=request.user)
        announcement_rows = (
            {
                "id": item.pk, "kind": "announcement", "title": item.title,
                "message": item.message, "link": AnnouncementSerializer().get_link(item),
                "link_label": item.link_label, "created_at": item.created_at, "read": item.read,
            }
            for item in announcements.order_by("-created_at", "-pk")[:stop]
        )
        reminder_rows = (
            {
                "id": item.pk, "kind": "renewal", "title": "Your listing term is ending soon",
                "message": (
                    f"Your listing is due to go offline on {timezone.localtime(item.expires_at):%d %B %Y}. "
                    "If you’d like to keep it visible, you can renew from Your listing."
                ),
                "link": "/dashboard?view=listings", "link_label": "View renewal options",
                "created_at": item.created_at, "read": item.read_at is not None,
            }
            for item in reminders.order_by("-created_at", "-pk")[:stop]
        )
        payments = PaymentNotice.objects.filter(owner=request.user)
        if payments.filter(reminder_rate__isnull=False).exists():
            valid_rate = unpaid().filter(owner=request.user).values_list("rate_id", flat=True).first()
            eligible = payments.filter(reminder_rate_id=valid_rate, reminder_rate__isnull=False,
                                       created_at__gte=timezone.now() - timedelta(hours=72))
            latest = eligible.order_by("-created_at").values_list("pk", flat=True).first()
            payments = payments.filter(~models.Q(event__startswith="reminder-") | models.Q(pk=latest))
        support = BillingConfiguration.objects.filter(pk=1).values_list("support_whatsapp", flat=True).first()
        payment_rows = (
            {"id": item.pk, "kind": "payment", "title": item.title, "message": item.message,
             **({"link": payment_link(item.reminder_rate), "link_label": "Pay now", "support": "/contact",
                 "whatsapp": "https://wa.me/" + support[1:] if support else ""} if item.reminder_rate_id else
                {"link": "/dashboard?view=billing", "link_label": "View billing"}),
             "created_at": item.created_at, "read": item.read_at is not None}
            for item in payments.select_related("reminder_rate__plan").order_by("-created_at", "-pk")[:stop]
        )
        ordered = merge(
            announcement_rows, reminder_rows, payment_rows,
            key=lambda item: (item["created_at"], item["kind"], item["id"]), reverse=True,
        )
        results = list(islice(ordered, offset, stop))
        return Response(self.get_serializer({
            "results": results[:limit],
            "unread": payments.filter(read_at__isnull=True).count() + announcements.filter(read=False).count() + reminders.filter(read_at__isnull=True).count(),
            "has_more": len(results) > limit,
        }).data)


class MarkDashboardNoticeRead(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request, kind, pk):
        if kind == "announcement":
            item = get_object_or_404(dashboard_announcements(request.user), pk=pk)
            AnnouncementRead.objects.get_or_create(owner=request.user, announcement=item)
        elif kind == "payment":
            item = get_object_or_404(PaymentNotice, pk=pk, owner=request.user)
            PaymentNotice.objects.filter(pk=item.pk, read_at__isnull=True).update(read_at=timezone.now())
        elif kind == "renewal":
            item = get_object_or_404(ListingExpiryNotice, pk=pk, profile__owner=request.user)
            ListingExpiryNotice.objects.filter(pk=item.pk, read_at__isnull=True).update(read_at=timezone.now())
        else:
            raise NotFound()
        return Response(status=204)
