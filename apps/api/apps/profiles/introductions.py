from string import Formatter

from django.core.exceptions import ValidationError

DEFAULT_TEMPLATE = (
    "Meet {name}, a companion based in {location}."
    "{age_sentence}{services_sentence}{nearby_sentence} Get in touch to learn more."
)
TEMPLATE_FIELDS = {
    "name",
    "town",
    "location",
    "age_sentence",
    "services_sentence",
    "nearby_sentence",
}


def validate_introduction_template(template):
    try:
        parts = list(Formatter().parse(template))
    except ValueError as error:
        raise ValidationError("Use complete placeholders in braces.") from error
    names = {name for _, name, _, _ in parts if name is not None}
    if "name" not in names or any(
        name is not None and (name not in TEMPLATE_FIELDS or format_spec or conversion)
        for _, name, format_spec, conversion in parts
    ):
        raise ValidationError(
            "Include {name}. You may also use {town}, {location}, {age_sentence}, {services_sentence} and {nearby_sentence}."
        )


def readable_list(names):
    if len(names) < 2:
        return next(iter(names), "")
    return f"{', '.join(names[:-1])} and {names[-1]}"


def render_introduction(profile, services):
    if (
        not profile.introduction_template
        or not profile.display_name
        or not profile.city_id
    ):
        return ""
    age = profile.public_age
    names = list(services)
    area = profile.area if profile.area and profile.area.publicly_visible else None
    location = ", ".join(
        dict.fromkeys(
            filter(
                None,
                [
                    area.name if area else "",
                    area.parent.name if area and area.parent_id else "",
                    profile.city.name,
                ],
            )
        )
    )
    nearby = (
        [
            place.name
            for place in profile.nearby_areas.all()
            if place.city_id == profile.city_id
            and place.pk != profile.area_id
            and place.publicly_visible
        ][:3]
        if "{nearby_sentence}" in profile.introduction_template
        else []
    )
    details = {
        "name": profile.display_name,
        "town": profile.city.name,
        "location": location,
        "age_sentence": f" They’re {age} years old." if age is not None else "",
        "services_sentence": "",
        "nearby_sentence": f" They’re also available around {readable_list(nearby)}."
        if nearby
        else "",
    }
    if len(profile.introduction_template.format_map(details).strip()) > 500:
        details["nearby_sentence"] = ""
    for count in range(len(names), 0, -1):
        selected = (
            ", ".join(names[:count]) if count < len(names) else readable_list(names)
        )
        ending = " and more." if count < len(names) else "."
        details["services_sentence"] = f" They offer {selected}{ending}"
        result = profile.introduction_template.format_map(details).strip()
        if len(result) <= 500:
            return result
    details["services_sentence"] = ""
    result = profile.introduction_template.format_map(details).strip()
    return result if len(result) <= 500 else f"{result[:497].rstrip()}…"
