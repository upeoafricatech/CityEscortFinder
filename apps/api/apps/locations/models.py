import uuid

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models


class Country(models.Model):
    code = models.CharField(max_length=2, primary_key=True)
    name = models.CharField(max_length=80)
    currency = models.CharField(max_length=3)
    division_label = models.CharField(max_length=40, default="Region")
    enabled = models.BooleanField(default=False)
    listed_in_directory = models.BooleanField(default=False)

    class Meta:
        ordering = ["name", "code"]
        verbose_name_plural = "countries"

    def __str__(self):
        return self.name


class Region(models.Model):
    country = models.ForeignKey(
        Country, on_delete=models.PROTECT, related_name="regions"
    )
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["country", "name"], name="region_name_unique"
            )
        ]

    def __str__(self):
        return f"{self.name}, {self.country.code}"


class City(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name="cities")
    name = models.CharField(max_length=100)
    listed_in_directory = models.BooleanField(default=False)

    class Meta:
        ordering = ["name", "id"]
        verbose_name_plural = "cities"
        constraints = [
            models.UniqueConstraint(fields=["region", "name"], name="city_name_unique")
        ]

    def __str__(self):
        return f"{self.name}, {self.region}"


class Area(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="areas")
    name = models.CharField(max_length=100)
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        related_name="local_areas",
        null=True,
        blank=True,
    )

    def clean(self):
        super().clean()
        if self.parent_id:
            parent = Area.objects.filter(pk=self.parent_id).first()
            if parent and (
                parent.pk == self.pk
                or parent.city_id != self.city_id
                or parent.parent_id
            ):
                raise ValidationError(
                    {"parent": "Choose a top-level neighbourhood in this town."}
                )
            if self.local_areas.exists():
                raise ValidationError(
                    {"parent": "Move this neighbourhood's local areas first."}
                )
        if self.local_areas.exclude(city_id=self.city_id).exists():
            raise ValidationError(
                {"city": "This neighbourhood and its local areas must share a town."}
            )
        if self.profile_set.exclude(city_id=self.city_id).exists():
            raise ValidationError(
                {"city": "This location is already used by profiles in another town."}
            )

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["city", "name"], name="area_name_unique")
        ]

    def __str__(self):
        return f"{self.name}, {self.city.name}"


class MassageAgency(models.Model):
    city = models.ForeignKey(City, on_delete=models.PROTECT)
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=280, blank=True)
    website = models.URLField(blank=True, validators=[URLValidator(schemes=["https"])])
    publication_consent = models.BooleanField(default=False)
    approved = models.BooleanField(default=False)

    class Meta:
        ordering = ["name", "pk"]
        verbose_name_plural = "Massage agencies"
        constraints = [
            models.UniqueConstraint(
                fields=["city", "name"], name="massage_agency_name_city_unique"
            ),
        ]

    @classmethod
    def published(cls):
        return cls.objects.filter(
            approved=True,
            publication_consent=True,
            city__listed_in_directory=True,
            city__region__country__enabled=True,
            city__region__country__listed_in_directory=True,
        )

    def __str__(self):
        return self.name
