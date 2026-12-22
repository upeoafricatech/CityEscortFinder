from django import template
from django.contrib.admin.templatetags.admin_list import result_headers, results

register = template.Library()


@register.inclusion_tag("admin/owner_sheet_results.html", takes_context=True)
def owner_sheet_results(context, cl):
    return {
        "opts": cl.opts,
        "preserved_filters": context.get("preserved_filters"),
        "cl": cl,
        "headers": cl.list_display,
        "rows": zip(results(cl), context["row_actions"]),
        "show_manage": context["show_manage"],
        "title": context["title"],
        "soft_delete": context.get("soft_delete"),
    }


# The same column may have several independent Django filters.
COLUMN_MAP = {
    "contentreport": {"scope": "profile", "held": "status"},
    "profile": {"city": "listing_location", "area": "listing_area", "paused": "publication_status",
                "show_age": "declared_age"},
    "user": {"email_verified_at": "verified", "last_login": "last_sign_in"},
    "listingservice": {"active": "availability"},
    "announcement": {"show_on_site": "show_on_dashboards", "published": "title"},
}
LABELS = {
    "profile": {"declared_age": "Age", "moderation_status": "Review", "membership": "Plan"},
    "country": {"enabled": "Market"},
}


@register.inclusion_tag("admin/console_columns.html")
def console_columns(cl, actions=""):
    model = cl.opts.model_name
    labels = {**getattr(cl.model_admin, "column_labels", {}), **LABELS.get(model, {})}
    filters = {}
    for spec in cl.filter_specs:
        name = getattr(spec, "field_path", None)
        if not name:
            continue
        key = COLUMN_MAP.get(model, {}).get(name, name)
        choices = list(spec.choices(cl))
        if name == "email_verified_at":
            for choice in choices:
                choice["display"] = {"Empty": "Unverified", "Not empty": "Verified"}.get(
                    str(choice["display"]), choice["display"])
        filters.setdefault(key, []).append({
            "title": spec.title, "choices": choices, "active": bool(spec.used_parameters),
        })

    columns = []
    search = bool(cl.search_fields)
    for index, (key, header) in enumerate(zip(cl.list_display, result_headers(cl), strict=True)):
        if key == "action_checkbox":
            columns.append({"checkbox": header["text"], "attrs": header["class_attrib"]})
            continue
        groups = filters.get(key, [])
        sort = str(index)
        order = cl.params.get("o", "").split(".")[0]
        selected = order in (sort, "-" + sort)
        columns.append({
            "attrs": header["class_attrib"], "label": labels.get(key, header["text"]),
            "name": header["text"] if model == "profile" else labels.get(key, header["text"]),
            "key": key, "groups": groups, "search": search,
            "active": any(group["active"] for group in groups) or (search and cl.query) or selected,
            "ascending": cl.get_query_string({"o": sort}) if header["sortable"] else "",
            "descending": cl.get_query_string({"o": "-" + sort}),
            "direction": ("descending" if order.startswith("-") else "ascending") if selected else "",
            "menu": groups or search or header["sortable"],
        })
        search = False
    keep = {key: value for key, value in cl.params.items() if key in ("_popup", "_to_field")}
    return {"market": cl.params.get("market"), "period_from": cl.params.get("period_from"),
            "period_to": cl.params.get("period_to"), "columns": columns, "actions": actions, "query": cl.query,
            "reset": cl.get_query_string(remove=[k for k in cl.params if k not in keep]),
            "unsort": cl.get_query_string(remove=["o"]), "clear_search": cl.get_query_string(remove=["q"])}
