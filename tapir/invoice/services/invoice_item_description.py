"""The frozen item description and its split into product name and period.

The builder freezes an invoice item as "<product>, <period>" (the period is either a date range or
"fällig am <date>"). The PDF prints product and period in separate columns, so the renderer splits
the description again. The format and the parser live together here so a change to one cannot
silently break the other.
"""

import re

_SEPARATOR = ", "

_PERIOD_RANGE = re.compile(r"^\d{2}\.\d{2}\.\d{4}\s*–\s*\d{2}\.\d{2}\.\d{4}$")


def format_item_description(label: str, period_text: str) -> str:
    """Freezes an item as ``"<label>, <period_text>"``."""
    return f"{label}{_SEPARATOR}{period_text}"


def parse_item_description(description: str) -> tuple[str, str]:
    """Splits a frozen description into ``(product_name, period_text)``.

    Only a trailing date range counts as the period; anything else (including a single "fällig am"
    date) stays part of the product name.
    """
    name, separator, period = description.rpartition(_SEPARATOR)
    if separator and _PERIOD_RANGE.match(period):
        return name, period
    return description, ""
