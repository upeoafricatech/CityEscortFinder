import re

from phonenumbers import (
    NumberParseException,
    PhoneNumberFormat,
    ValidationResult,
    country_code_for_region,
    format_number,
    is_possible_number_with_reason,
    parse,
)


def calling_code_for_country(country):
    code = country_code_for_region(country or "")
    return f"+{code}" if code else ""


def normalize_whatsapp_number(phone, country):
    if not re.fullmatch(r"\+?[0-9 ().-]+", phone.strip()):
        return None
    code = country_code_for_region(country or "")
    try:
        number = parse(phone, country if code else None)
    except NumberParseException:
        return None
    if code and number.country_code != code:
        return None
    if is_possible_number_with_reason(number) != ValidationResult.IS_POSSIBLE:
        return None
    return format_number(number, PhoneNumberFormat.E164)
