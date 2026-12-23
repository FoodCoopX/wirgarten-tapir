import datetime
import io
import re

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.utils.translation import gettext_lazy as _
from lxml import etree

from tapir.wirgarten.models import GrowingPeriod, ProductType
from tapir.wirgarten.utils import format_date


def validate_growing_period_overlap(start_date: datetime.date, end_date: datetime.date):
    """
    Validates if the given start and end dates would overlap with and existing GrowingPeriod.

    :param start_date: the start date of the new growing period
    :param end_date: the end date of the new growing period
    """

    query = GrowingPeriod.objects.filter(
        start_date__lte=end_date, end_date__gte=start_date
    )
    if query.exists():
        colliding = query.first()
        raise ValidationError(
            f"{_('The growing periods must not overlap! Colliding period:')} {colliding.start_date} - {colliding.end_date}"
        )


def validate_date_range(start_date: datetime.date, end_date: datetime.date):
    """
    Validates if the given date range is valid.

    :param start_date: the start of the date range
    :param end_date: the end of a date range
    """

    if start_date > end_date:
        raise ValidationError(
            f"{_('The start date must be before the end date!')} start: {start_date}, end: {end_date}"
        )

    if start_date == end_date:
        raise ValidationError(
            f"{_('The start date must not be the same as the end date!')} start: {start_date}, end: {end_date}"
        )


def validate_html(html: str):
    """
    Validates if the given string is HTML conform and if all tags are closing.

    :param html: the html string
    """

    def find_next_unclosed(text):
        """Finds the next unclosed HTML tag"""
        tag_stack = []
        # Get an iterator of all tags in file.
        tag_regex = re.compile(r"<(/?[^/>]*)>", re.DOTALL)
        tags = tag_regex.finditer(text)
        for tag in tags:
            # If it is a closing tag check if it matches the last opening tag.
            if re.match(r"</([^>]*)>", tag.group()):
                top_tag = tag_stack[-1]
                if top_tag.groups()[0] == tag.groups()[0][1:]:
                    tag_stack.pop()
                else:
                    unclosed = tag_stack.pop()
                    return (unclosed.start(), unclosed.end())
            else:
                tag_stack.append(tag)

        if len(tag_stack) > 0:
            unclosed = tag_stack.pop()
            return (unclosed.start(), unclosed.end())

    try:
        etree.parse(io.StringIO(html), etree.HTMLParser(recover=False))
    except Exception as e:
        raise ValidationError("Invalid HTML! Details: " + str(e))

    position = find_next_unclosed(html)
    if position:
        tag = html[position[0] : position[1]]
        raise ValidationError(f"Unclosed HTML tag {tag} at {position}!")


def validate_iso_datetime(date_as_string: str):
    try:
        datetime.datetime.fromisoformat(date_as_string)
    except ValueError as e:
        raise ValidationError(f"Invalid date: {date_as_string}, error: {e}")


def validate_base_product_type_exists(base_product_type_id: str):
    if base_product_type_id is None:
        return

    if not ProductType.objects.exists():
        # This allows the creation of the parameter on fresh installs
        return

    if not ProductType.objects.filter(id=base_product_type_id).exists():
        raise ValidationError(
            f"Ungültige Produktanteil ID ({base_product_type_id}). Versuche die Seite neue zu laden. Wenn das Problem wieder auftaucht, wende dich bitte an die Verwaltung."
        )


def validate_date_is_first_of_month(date: datetime.date):
    if date.day != 1:
        raise ValidationError(
            f"Ungültiges Datum: {format_date(date)}, nur Monatserste sind erlaubt."
        )


def validate_optional_url(value: str):
    if value == "":
        return
    URLValidator()(value)
