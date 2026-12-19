from django import template
from django.contrib.admin.templatetags.admin_list import result_headers, results

register = template.Library()


@register.inclusion_tag("admin/owner_sheet_results.html", takes_context=True)
def owner_sheet_results(context, cl):
    labels = cl.model_admin.column_labels
    return {
        "opts": cl.opts,
        "preserved_filters": context.get("preserved_filters"),
        "headers": [
            {**header, "text": labels.get(field, header["text"])}
            for field, header in zip(cl.list_display, result_headers(cl))
        ],
        "rows": zip(results(cl), context["row_actions"]),
        "show_manage": context["show_manage"],
        "title": context["title"],
        "soft_delete": context.get("soft_delete"),
    }
