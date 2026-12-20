from urllib.parse import urlencode
from uuid import UUID

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path
from django.views.decorators.http import require_POST

from .admin_forms import AreaQuickForm, CityQuickForm, RegionQuickForm, place_form
from .models import Area, City, Region


def selected_pk(raw, kind):
    try:
        return kind(raw)
    except (TypeError, ValueError):
        return None


class CountryPlacesAdmin:
    def get_urls(self):
        return [
            path(
                "<str:country_code>/places/",
                self.admin_site.admin_view(require_POST(self.update_places)),
                name="locations_country_places",
            ),
            *super().get_urls(),
        ]

    def related_admin(self, model):
        return self.admin_site.get_model_admin(model)

    def panel_url(self, country, region=None, city=None, query="", *, location=None):
        selected = {
            "places": country.pk,
            "region": region,
            "city": city,
            "location": location,
        }
        params = urlencode({key: value for key, value in selected.items() if value})
        if query:
            params += "&" + urlencode({"q": query})
        return f"{self.admin_url('changelist')}?{params}#places-{country.pk}"

    def place_editor_url(self, request, model_admin, obj):
        if obj is not None and model_admin.has_change_permission(request, obj):
            return f"{model_admin.admin_url('change', obj)}?from_countries=1"
        return ""

    def changelist_view(self, request, extra_context=None):
        params = request.GET.copy()
        code = params.pop("places", [None])[-1]
        region_pk = selected_pk(params.pop("region", [""])[-1], int)
        city_pk = selected_pk(params.pop("city", [""])[-1], UUID)
        location_pk = selected_pk(params.pop("location", [""])[-1], UUID)
        neighbourhood = params.pop("neighbourhood", [""])[-1].strip()
        visibility = params.pop("visibility", [""])[-1]
        request.GET = params
        response = super().changelist_view(request, extra_context)
        if (
            not isinstance(response, TemplateResponse)
            or "cl" not in response.context_data
        ):
            return response
        context = response.context_data
        countries = context["cl"].result_list
        country = self.get_queryset(request).filter(pk=code).first() if code else None
        if country and not self.has_view_or_change_permission(request, country):
            raise PermissionDenied
        query = context["cl"].query
        context["country_rows"] = [
            (obj, actions, self.panel_url(obj, query=query))
            for obj, actions in zip(countries, context["row_actions"])
        ]
        if country is not None:
            context["places"] = self.places_context(
                request, country, region_pk, city_pk, location_pk
            )
            selected = context["places"]["selected_group"]
            if selected:
                selected["matches"] = [
                    row for row in selected["children"]
                    if neighbourhood.casefold() in row["object"].name.casefold()
                    and (visibility not in ("visible", "hidden")
                         or row["object"].publicly_visible == (visibility == "visible"))
                ]
                context.update(neighbourhood=neighbourhood, visibility=visibility)
        return response

    def places_context(self, request, country, region_pk, city_pk, location_pk):
        region_admin, city_admin, area_admin = map(
            self.related_admin, (Region, City, Area)
        )
        regions = (
            region_admin.get_queryset(request).filter(country=country).order_by("name")
            if region_admin.has_view_or_change_permission(request)
            else Region.objects.none()
        )
        region = regions.filter(pk=region_pk).first() if region_pk else None
        cities = (
            city_admin.get_queryset(request)
            .filter(region__in=regions)
            .select_related("region")
            if city_admin.has_view_or_change_permission(request)
            else City.objects.none()
        )
        if region:
            cities = cities.filter(region=region)
        city = cities.filter(pk=city_pk).first() if city_pk else None
        if city and not region:
            region = city.region
            cities = cities.filter(region=region)
        areas = (
            area_admin.get_queryset(request).filter(city=city).select_related("parent")
            if city and area_admin.has_view_or_change_permission(request)
            else Area.objects.none()
        )
        can_add_area = city and area_admin.has_add_permission(request)
        groups = {}
        for area in areas:
            if area.parent_id is None:
                groups[area.pk] = {
                    "location": self.place_row(request, area_admin, area),
                    "children": [],
                }
        for area in areas:
            if area.parent_id in groups:
                groups[area.parent_id]["children"].append(
                    self.place_row(request, area_admin, area)
                )
        for pk, group in groups.items():
            group["url"] = self.panel_url(country, region.pk, city.pk, location=pk)
        settings_url = self.place_editor_url(request, self, country)
        if settings_url:
            selection = {
                "region": region.pk if region else None,
                "city": city.pk if city else None,
                "location": location_pk if location_pk in groups else None,
            }
            settings_url += "&" + urlencode(
                {key: value for key, value in selection.items() if value}
            )
        return {
            "country": country,
            "settings_url": settings_url,
            "region": self.place_row(request, region_admin, region) if region else None,
            "city": self.place_row(request, city_admin, city) if city else None,
            "regions": regions,
            "cities": cities,
            "groups": list(groups.values()),
            "selected_group": groups.get(location_pk),
            "location_pk": location_pk,
            "can_add_neighbourhood": can_add_area,
            "region_form": place_form(RegionQuickForm, "country", country)
            if region_admin.has_add_permission(request)
            else None,
            "city_form": place_form(CityQuickForm, "region", region)
            if region and city_admin.has_add_permission(request)
            else None,
            "location_form": place_form(AreaQuickForm, "city", city)
            if can_add_area
            else None,
        }

    def place_row(self, request, model_admin, obj):
        return {
            "object": obj,
            "edit_url": self.place_editor_url(request, model_admin, obj),
            "can_delete": model_admin.has_delete_permission(request, obj),
        }

    def update_places(self, request, country_code):
        country = get_object_or_404(self.get_queryset(request), pk=country_code)
        if not self.has_view_or_change_permission(request, country):
            raise PermissionDenied
        action = request.POST.get("action")
        region_pk = selected_pk(request.POST.get("region", ""), int)
        city_pk = selected_pk(request.POST.get("city", ""), UUID)
        location_pk = selected_pk(request.POST.get("location", ""), UUID)
        region = (
            get_object_or_404(
                self.related_admin(Region).get_queryset(request),
                pk=region_pk,
                country=country,
            )
            if region_pk
            else None
        )
        city = (
            get_object_or_404(
                self.related_admin(City).get_queryset(request),
                pk=city_pk,
                region=region,
            )
            if city_pk
            else None
        )
        location = (
            get_object_or_404(
                self.related_admin(Area).get_queryset(request),
                pk=location_pk,
                city=city,
                parent__isnull=True,
            )
            if location_pk and city
            else None
        )
        if action in {"approve", "reject"} and city:
            self.review_area(request, city, location, action == "approve")
        elif action == "region":
            added = self.add_place(request, RegionQuickForm, "country", country)
            if added is not None:
                region, city, location = added, None, None
        elif action == "city" and region:
            added = self.add_place(request, CityQuickForm, "region", region)
            if added is not None:
                city, location = added, None
        elif action == "location" and city:
            location = self.add_place(request, AreaQuickForm, "city", city) or location
        elif action == "area" and city and location:
            self.add_place(request, AreaQuickForm, "city", city, location=location)
        elif action == "delete":
            kind = request.POST.get("place_kind")
            if (
                kind == "region"
                and region
                and self.delete_place(request, Region, region.pk, country=country)
            ):
                region, city, location = None, None, None
            elif (
                kind == "city"
                and city
                and self.delete_place(request, City, city.pk, region=region)
            ):
                city, location = None, None
            elif (
                kind == "location"
                and location
                and self.delete_place(
                    request, Area, location.pk, city=city, parent__isnull=True
                )
            ):
                location = None
            elif kind == "area" and location:
                self.delete_place(
                    request,
                    Area,
                    selected_pk(request.POST.get("area", ""), UUID),
                    city=city,
                    parent=location,
                )
        else:
            raise PermissionDenied
        return redirect(
            self.panel_url(
                country,
                region.pk if region else None,
                city.pk if city else None,
                request.POST.get("q", ""),
                location=location.pk if location else None,
            )
        )

    def add_place(self, request, form_class, parent_name, parent, *, location=None):
        model_admin = self.related_admin(form_class._meta.model)
        if not model_admin.has_add_permission(request):
            raise PermissionDenied
        form = place_form(
            form_class, parent_name, parent, data=request.POST, location=location
        )
        if not form.is_valid():
            for errors in form.errors.values():
                for error in errors:
                    self.message_user(request, error, messages.ERROR)
            return None
        try:
            with transaction.atomic():
                obj = form.save()
                model_admin.log_addition(
                    request,
                    obj,
                    model_admin.construct_change_message(request, form, [], add=True),
                )
        except IntegrityError:
            self.message_user(
                request,
                "This place could not be added. Check whether it already exists.",
                messages.ERROR,
            )
            return None
        self.message_user(request, f"{obj.name} added.", messages.SUCCESS)
        return obj

    @transaction.atomic
    def review_area(self, request, city, location, approved):
        area_admin = self.related_admin(Area)
        area_pk = selected_pk(request.POST.get("area", ""), UUID)
        area = get_object_or_404(
            area_admin.get_queryset(request).select_for_update(),
            pk=area_pk,
            city=city,
        )
        if area.parent_id != (location.pk if location else None) and area != location:
            raise PermissionDenied
        if not area_admin.has_change_permission(request, area):
            raise PermissionDenied
        if approved == area.approved:
            return
        area.approved = approved
        area.save(update_fields=["approved"])
        label = "Approved" if approved else "Rejected"
        area_admin.log_change(request, area, f"{label} neighbourhood.")
        self.message_user(request, f"{area.name} {label.lower()}.", messages.SUCCESS)

    def delete_place(self, request, model, pk, **scope):
        model_admin = self.related_admin(model)
        try:
            with transaction.atomic():
                obj = get_object_or_404(
                    model_admin.get_queryset(request).select_for_update(),
                    pk=pk,
                    **scope,
                )
                if not model_admin.has_delete_permission(request, obj):
                    raise PermissionDenied
                name = obj.name
                if any(
                    relation.related_model._base_manager.filter(
                        **{relation.field.name: obj}
                    ).exists()
                    for relation in obj._meta.related_objects
                ):
                    self.message_user(
                        request,
                        f"{name} is used by other records and could not be deleted.",
                        messages.ERROR,
                    )
                    return False
                model_admin.log_deletions(request, [obj])
                model_admin.delete_model(request, obj)
        except IntegrityError:
            self.message_user(
                request,
                "This place acquired a linked record and could not be deleted.",
                messages.ERROR,
            )
            return False
        self.message_user(request, f"{name} deleted.", messages.SUCCESS)
        return True
