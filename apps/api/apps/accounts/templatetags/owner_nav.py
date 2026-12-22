from django import template
from django.urls import reverse
from django.utils.safestring import mark_safe

register = template.Library()

LABELS = {
    "Profile": "Escorts",
    "ListingService": "Services",
    "IntroductionTemplate": "Introductions",
    "ContentReport": "Reports",
    "ProfileReview": "Reviews",
    "Country": "Countries",
    "Region": "Regions",
    "City": "Cities",
    "Area": "Neighbourhoods",
    "MassageAgency": "Agencies",
    "MembershipPlan": "Plans",
    "Subscription": "Subscriptions",
    "MembershipReceipt": "Receipts",
    "User": "Accounts",
    "ListingOnboarding": "Onboarding",
    "Group": "Permissions",
    "Announcement": "Announcements",
}

GROUPS = (
    ("Directory", ("Profile", "MassageAgency")),
    ("Finance", ("MembershipReceipt", "Subscription", "MembershipPlan")),
    ("Moderation", ("ContentReport", "ProfileReview")),
    ("Directory setup", ("Country", "Region", "City", "Area", "ListingService", "IntroductionTemplate")),
    ("Community", ("User", "Announcement")),
)


PATHS = {
    "Readiness": '<path d="M12 2.5 21 6v6c0 4-4 7.5-9 10-5-2.5-9-6-9-10V6zM8 12l3 3 5-6"/>',
    "Settings": '<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="3" fill="var(--sidebar)"/><circle cx="16" cy="17" r="3" fill="var(--sidebar)"/>',
    "Admin": '<path d="m12 3 8 3v6c0 4-4 7-8 9-4-2-8-5-8-9V6z"/><path d="m8 12 3 3 5-6"/>',
    "Activity logs": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M5 12h3l2-4 3 8 2-4h4"/>',
    "Overview": '<path d="M4 13.2 12 6l8 7.2"/><path d="M7.5 12.2V19h9v-6.8"/>',
    "Escorts": '<rect x="3.5" y="5" width="17" height="14" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M5.8 16c.5-1.4 1.6-2.1 3.2-2.1s2.7.7 3.2 2.1M15 10h3m-3 4h3"/>',
    "Services": '<path d="M8 7h11M8 12h11M8 17h11"/><path d="M4.5 7h.1M4.5 12h.1M4.5 17h.1"/>',
    "Introductions": '<path d="M6 5.5h9l3 3V19H6z"/><path d="M15 5.5V9h3.5"/>',
    "Reports": '<path d="M6 4.5h8l4 4V19.5H6z"/><path d="M9 13h6M9 16h4"/>',
    "Reviews": '<path d="m12 4 2.5 5.1 5.6.8-4.1 4 .9 5.6-4.9-2.6-4.9 2.6.9-5.6-4.1-4 5.6-.8z"/>',
    "Countries": '<circle cx="12" cy="12" r="7.5"/><path d="M4.5 12h15M12 4.5c2 2.2 2 12.8 0 15M12 4.5c-2 2.2-2 12.8 0 15"/>',
    "Regions": '<path d="M5 7.5 12 4l7 3.5v9L12 20l-7-3.5z"/>',
    "Cities": '<path d="M4 19.5h16"/><path d="M6 19.5V9.5L12 6l6 3.5v10"/><path d="M10 19.5v-4h4v4"/>',
    "Neighbourhoods": '<path d="M12 20s6-5.1 6-9.2A6 6 0 0 0 6 10.8C6 14.9 12 20 12 20z"/><circle cx="12" cy="10.5" r="1.7"/>',
    "Agencies": '<circle cx="8" cy="9" r="2"/><circle cx="16" cy="9" r="2"/><path d="M3.8 17.5c.6-2 2-3 4.2-3s3.6 1 4.2 3M12 14.8c.5-1.6 1.6-2.4 3.6-2.4 2.2 0 3.6 1 4.2 3"/>',
    "Plans": '<path d="M5 7.5h14v9H5z"/><path d="M5 11h14"/>',
    "Subscriptions": '<rect x="4" y="6" width="16" height="12" rx="1.6"/><path d="M4 10h16"/>',
    "Billing": '<rect x="4" y="6" width="16" height="12" rx="2"/><path d="M4 10h16m-12 4h3"/>',
    "Receipts": '<path d="M7 4.5h10v15l-2-1.2-2 1.2-2-1.2-2 1.2-2-1.2z"/><path d="M9.5 9h5M9.5 12.5h5"/>',
    "Accounts": '<circle cx="12" cy="8.5" r="2.6"/><path d="M6.2 18.2c.9-2.6 2.8-3.8 5.8-3.8s4.9 1.2 5.8 3.8"/><circle cx="12" cy="12" r="8"/>',
    "Onboarding": '<path d="M5 12.5 9.2 17 19 7"/>',
    "Permissions": '<rect x="5" y="10" width="14" height="9" rx="1.5"/><path d="M8 10V8a4 4 0 0 1 8 0v2"/>',
    "Announcements": '<path d="M5 10v4l11 3.2V6.8L5 10z"/><path d="M16 9.2a3.6 3.6 0 0 1 0 5.6"/>',
}


def svg(name):
    body = PATHS.get(name, PATHS["Overview"])
    return mark_safe(
        '<svg class="owner-ico" viewBox="0 0 24 24" aria-hidden="true" fill="none" '
        'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
        f'stroke-linejoin="round">{body}</svg>'
    )


def navigation_item(model, path):
    url = model.get("admin_url")
    if not url:
        return None
    name = LABELS.get(model["object_name"], model["name"])
    return {
        "name": name,
        "icon": svg(name),
        "url": url,
        "add_url": model.get("add_url") if name == "Announcements" else "",
        "current": path.startswith(url),
    }


@register.filter
def column_key(class_attrib):
    for part in str(class_attrib).replace('"', " ").split():
        if part.startswith("column-"):
            return part.removeprefix("column-")
    return ""


@register.filter
def lookup(mapping, key):
    if not key or not isinstance(mapping, dict):
        return None
    return mapping.get(key)


@register.simple_tag
def sheet_filters(cl):
    columns = {}
    active = False
    for spec in cl.filter_specs:
        field_path = getattr(spec, "field_path", "")
        if not field_path:
            continue
        choices = list(spec.choices(cl))
        is_active = any(
            choice.get("selected")
            and str(choice.get("display")) not in {"All", "Any", "Any date"}
            for choice in choices
        )
        active = active or is_active
        columns[field_path] = {"choices": choices, "active": is_active}
    if cl.opts.model_name == "profile":
        for field, column in (("city", "listing_location"), ("area", "listing_area")):
            if field in columns:
                columns[column] = columns[field]
    return {
        "by_column": columns,
        "active": active,
        "clear_url": cl.clear_all_filters_qs,
    }


@register.inclusion_tag("admin/owner_nav.html", takes_context=True)
def owner_navigation(context):
    indexed = {
        model["object_name"]: model
        for app in context.get("available_apps") or []
        for model in app["models"]
    }
    path = context["request"].path
    used = (
        {"Region", "City", "Area"}
        if indexed.get("Country", {}).get("admin_url")
        else set()
    )
    used.update({"Group", "ListingOnboarding"})
    sections = []
    for title, names in GROUPS:
        items = []
        for name in names:
            if name in used:
                continue
            model = indexed.get(name)
            item = navigation_item(model, path) if model else None
            if item:
                used.add(name)
                items.append(item)
                if name == "User" and context["request"].user.is_superuser:
                    staff_url = reverse("admin:staff-directory")
                    items.append({"name": "Admin", "icon": svg("Admin"), "url": staff_url,
                                  "current": path.startswith(staff_url) or path == reverse("admin:invite-owner")})
        if title == "Finance" and context["request"].user.is_superuser:
            billing_url = reverse("admin:finance")
            items.insert(0, {
                "name": "Payments",
                "icon": svg("Billing"),
                "url": billing_url,
                "current": path.startswith(billing_url),
            })
            methods_url = reverse("admin:billing")
            items.append({"name": "Payment methods", "icon": svg("Settings"), "url": methods_url,
                          "current": path.startswith(methods_url)})
        if items:
            sections.append({"title": title, "items": items})
    other = []
    for name, model in indexed.items():
        if name in used:
            continue
        item = navigation_item(model, path)
        if item:
            other.append(item)
    if other:
        sections.append({"title": "Other", "items": other})
    if context["request"].user.is_superuser:
        log_url = reverse("admin:activity-log")
        ready_url = reverse("admin:production-readiness")
        sections.append({"title": "Operations", "items": [{
            "name": "Production readiness", "icon": svg("Readiness"), "url": ready_url, "current": path == ready_url,
        }, {
            "name": "Activity logs", "icon": svg("Activity logs"), "url": log_url, "current": path.startswith(log_url),
        }, {"name": "Settings", "icon": svg("Settings"), "url": reverse("admin:platform-settings"),
            "current": path.startswith(reverse("admin:platform-settings"))}]})
    from config.staff_access import console_role
    role = console_role(context["request"].user)
    if role != "admin":
        sections = []
    items = []
    for label, route, roles in (
        ("Review desk", "review-desk", ("admin", "moderator", "verifier")),
        ("Account help", "member-assistance", ("admin", "support")),
        ("Reports", "profiles_contentreport_changelist", ("moderator",)),
        ("Activity logs", "activity-log", ("audit",)),
        ("Announcements", "announcements_announcement_changelist", ("content",)),
        ("Payments", "finance", ("finance",)),
        ("Receipts", "subscriptions_membershipreceipt_changelist", ("finance",)),
        ("Subscriptions", "subscriptions_subscription_changelist", ("finance",)),
    ):
        if role in roles:
            url = reverse("admin:" + route)
            items.append({"name": label, "url": url, "icon": svg(label), "current": path.startswith(url)})
    if items:
        sections.append({"title": "Staff tools", "items": items})
    overview = reverse("admin:index")
    return {
        "sections": sections,
        "overview_icon": svg("Overview"),
        "overview_current": path.rstrip("/") == overview.rstrip("/"),
    }
