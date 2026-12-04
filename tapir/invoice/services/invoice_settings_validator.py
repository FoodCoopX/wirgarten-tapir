"""The settings of an invoice that live next to the member: the SEPA mandate reference and the
company address.

Note the site address convention: ``SITE_CITY`` holds "post code and city" in one value, so the
post code is split off here instead of introducing a second parameter that would duplicate it.
"""


def split_postcode_and_city(postcode_and_city: str) -> tuple[str, str]:
    """ "21339 Lüneburg" -> ("21339", "Lüneburg"); no leading digits -> ("", whole value)."""
    value = (postcode_and_city or "").strip()
    head, separator, tail = value.partition(" ")
    if separator and head.isdigit():
        return head, tail.strip()
    return "", value
