import json
from pathlib import Path

from django import forms
from django.conf import settings
from django.core.validators import RegexValidator

from .contact import calling_code_for_country
from .models import Area, City, Country, Region

COUNTRY_GROUPS = json.loads(
    Path(__file__).with_name("country_catalog.json").read_text(encoding="utf-8")
)
COUNTRY_NAMES = {
    code: name for group in COUNTRY_GROUPS.values() for code, name in group.items()
}
COUNTRY_OPTION_LABELS = {
    code: " · ".join(filter(None, (name, code, calling_code_for_country(code))))
    for code, name in COUNTRY_NAMES.items()
}


class CountryForm(forms.ModelForm):
    currency = forms.CharField(
        max_length=3,
        min_length=3,
        label="Currency code",
        validators=[
            RegexValidator(r"^[A-Za-z]{3}$", "Enter a three-letter currency code.")
        ],
    )

    class Meta:
        model = Country
        fields = ("name", "code", "currency", "listed_in_directory", "enabled")
        help_texts = {
            "listed_in_directory": "Show this country in onboarding and public location filters.",
            "enabled": "Allow eligible listings to go live in this country.",
        }

    def clean_currency(self):
        return self.cleaned_data["currency"].upper()

    def clean_enabled(self):
        enabled = self.cleaned_data["enabled"]
        if settings.PRODUCTION and enabled and not self.instance.enabled:
            from apps.accounts.management.commands.check_release import assess

            result = assess(quick=True)
            if result["status"] == "blocked":
                raise forms.ValidationError("Opening blocked. Review Production readiness in Operations.")
        return enabled


class CountryAddForm(CountryForm):
    code = forms.ChoiceField(label="Country or territory")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        existing = set(Country.objects.values_list("code", flat=True))
        self.fields["code"].choices = [
            ("", "Choose a country or territory"),
            *(
                (
                    continent,
                    [
                        (code, COUNTRY_OPTION_LABELS[code])
                        for code in countries
                        if code not in existing
                    ],
                )
                for continent, countries in COUNTRY_GROUPS.items()
            ),
        ]
        for status in ("listed_in_directory", "enabled"):
            self.fields[status].initial = False
            self.fields[status].disabled = True

    def clean_code(self):
        code = self.cleaned_data["code"]
        self.instance.name = COUNTRY_NAMES[code]
        return code


class RegionQuickForm(forms.ModelForm):
    class Meta:
        model = Region
        fields = ("country", "name")


class CityQuickForm(forms.ModelForm):
    class Meta:
        model = City
        fields = ("region", "name", "listed_in_directory")
        labels = {"listed_in_directory": "Show in location pickers"}


class AreaQuickForm(forms.ModelForm):
    class Meta:
        model = Area
        fields = ("city", "name", "parent")


def place_form(form_class, parent_name, parent, *, data=None, location=None):
    form = form_class(
        data,
        prefix=form_class._meta.model._meta.model_name,
        initial={parent_name: parent.pk},
        label_suffix="",
    )
    parent_field = form.fields[parent_name]
    parent_field.queryset = parent_field.queryset.filter(pk=parent.pk)
    parent_field.disabled = True
    parent_field.widget = forms.HiddenInput()
    form.fields["name"].label = {
        RegionQuickForm: "Region name",
        CityQuickForm: "City name",
        AreaQuickForm: "Neighbourhood name",
    }[form_class]
    if form_class is AreaQuickForm:
        form.fields["name"].label = (
            "Neighbourhood name" if location else "Location name"
        )
        parent_field = form.fields["parent"]
        parent_field.initial = location.pk if location else None
        parent_field.queryset = parent.areas.filter(pk=parent_field.initial)
        parent_field.disabled = True
        parent_field.widget = forms.HiddenInput()
    return form
