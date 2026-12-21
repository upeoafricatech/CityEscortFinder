from django import template

from apps.announcements.models import Announcement

register = template.Library()


@register.inclusion_tag("admin/owner_notices.html", takes_context=True)
def owner_notices(context):
    from config.review_alerts import push_key, summary

    alerts = summary()
    published = Announcement.objects.filter(published=True).exclude(
        created_by=context["request"].user
    )
    count = published.count()
    return {
        "csrf_token": context["csrf_token"],
        "reviews": alerts,
        "push_key": push_key(),
        "announcement_count": count,
        "notices": list(published[:8]),
        "notice_count": count + alerts["count"],
    }
