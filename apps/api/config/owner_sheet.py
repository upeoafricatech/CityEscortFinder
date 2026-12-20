from datetime import date

from django.contrib import admin, messages
from django.contrib.admin.options import IS_POPUP_VAR
from django.contrib.admin.utils import quote
from django.contrib.admin.widgets import RelatedFieldWidgetWrapper
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse


class OwnerSheetFields:
    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if field and isinstance(field.widget, RelatedFieldWidgetWrapper):
            field.widget = field.widget.widget
        return field


class OwnerSheetAdmin(OwnerSheetFields):
    actions = None
    change_list_template = "admin/owner_sheet_change_list.html"
    change_form_template = "admin/owner_sheet_change_form.html"
    sheet_title = ""
    record_name = ""
    column_labels = {}

    def admin_url(self, action, obj=None):
        opts = self.model._meta
        args = [quote(obj.pk)] if obj is not None else None
        return reverse(
            f"admin:{opts.app_label}_{opts.model_name}_{action}",
            args=args,
            current_app=self.admin_site.name,
        )

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(
            request,
            {
                "title": self.sheet_title,
                "record_name": self.record_name,
                "add_url": self.admin_url("add"),
                **(extra_context or {}),
            },
        )
        if isinstance(response, TemplateResponse) and "cl" in response.context_data:
            cl = response.context_data["cl"]
            can_edit = self.has_change_permission(request) and not cl.is_popup
            can_delete = self.has_delete_permission(request) and not cl.is_popup
            response.context_data.update(
                show_manage=can_edit or can_delete,
                show_delete=can_delete,
                row_actions=[
                    {
                        "name": obj,
                        "edit_url": self.admin_url("change", obj)
                        if can_edit and self.has_change_permission(request, obj)
                        else "",
                        "delete_url": self.admin_url("delete", obj)
                        if can_delete and self.has_delete_permission(request, obj)
                        else "",
                    }
                    for obj in cl.result_list
                ],
            )
        return response

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        context = {"title": self.record_name.capitalize()}
        if object_id is None and IS_POPUP_VAR not in request.GET:
            context["title"] = f"New {self.record_name}"
        return super().changeform_view(
            request, object_id, form_url, {**context, **(extra_context or {})}
        )

    def render_delete_form(self, request, context):
        if request.POST.get("_sheet_delete") and context["protected"]:
            self.message_user(
                request,
                f"{context['object']} could not be deleted because other records use it.",
                messages.ERROR,
            )
            return redirect(self.admin_url("changelist"))
        return super().render_delete_form(request, context)


class OverviewScope(admin.ListFilter):
    title = "Overview selection"

    def __init__(self, request, params, model, model_admin):
        super().__init__(request, params, model, model_admin)
        self.model_name = model._meta.model_name
        for key in self.expected_parameters():
            if key in params:
                self.used_parameters[key] = params.pop(key)[-1]

    def expected_parameters(self):
        return ("market", "period_from", "period_to")

    def has_output(self):
        return bool(self.used_parameters)

    def choices(self, changelist):
        return ()

    def queryset(self, request, queryset):
        params = self.used_parameters
        if self.model_name != "user" and params.get("market"):
            queryset = queryset.filter(city__region__country_id=params["market"])
        if self.model_name in ("profile", "user"):
            field = "date_joined" if self.model_name == "user" else "created_at"
            for key, op in (("period_from", "gte"), ("period_to", "lte")):
                if params.get(key):
                    try:
                        day = date.fromisoformat(params[key])
                    except ValueError:
                        return queryset.none()
                    queryset = queryset.filter(**{f"{field}__date__{op}": day})
        return queryset
