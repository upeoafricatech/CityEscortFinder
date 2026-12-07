from django import template

from apps.announcements.models import Announcement

register = template.Library()


@register.inclusion_tag("admin/owner_notices.html", takes_context=True)
def owner_notices(context):
    published = Announcement.objects.filter(published=True).exclude(
        created_by=context["request"].user
    )
    return {
        "notices": list(published[:8]),
        "notice_count": published.count(),
    }
