from django import template

from apps.announcements.models import Announcement

register = template.Library()


@register.inclusion_tag("admin/owner_notices.html")
def owner_notices():
    published = Announcement.objects.filter(published=True)
    return {
        "notices": list(published[:8]),
        "notice_count": published.count(),
    }
