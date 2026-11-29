from django.contrib import admin

from .models import Area, City, Country, MassageAgency, Region


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "currency", "listed_in_directory", "enabled")
    list_filter = ("listed_in_directory", "enabled")
    search_fields = ("name", "code")


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ("name", "country")
    search_fields = ("name", "country__name")


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ("name", "region", "listed_in_directory")
    list_filter = ("region__country", "listed_in_directory")
    search_fields = ("name", "region__name")
    autocomplete_fields = ("region",)


@admin.register(Area)
class AreaAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "city")
    list_filter = ("city__region__country", "city")
    list_select_related = ("city", "parent")
    search_fields = ("name", "parent__name", "city__name")
    autocomplete_fields = ("city", "parent")

    def get_search_results(self, request, queryset, search_term):
        queryset, duplicates = super().get_search_results(
            request, queryset, search_term
        )
        if (
            request.GET.get("field_name") == "parent"
            and request.GET.get("model_name") == "area"
        ):
            queryset = queryset.filter(parent__isnull=True)
        return queryset, duplicates


@admin.register(MassageAgency)
class MassageAgencyAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "approved", "publication_consent")
    list_filter = ("approved", "publication_consent", "city__region__country")
    search_fields = ("name", "city__name")
    autocomplete_fields = ("city",)

    def save_model(self, request, obj, form, change):
        if change and {"name", "description", "website", "city"}.intersection(
            form.changed_data
        ):
            obj.approved = False
        super().save_model(request, obj, form, change)
