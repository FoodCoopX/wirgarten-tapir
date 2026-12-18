"""When the automatic invoice mails go out.

The cron runs every 15 minutes and asks this service whether the configured send day and time
have been reached. The day is counted from the first of the month (0 = first). From that day on
every run mails all documents that are still unsent, so a missed run and a document that appears
later in the month are caught up on the next run.
"""

import datetime
import re

from django.core.exceptions import ValidationError

from tapir.configuration.parameter import get_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys

# HH:MM, 24-hour clock. The cron checks every 15 minutes, so a time between two runs is reached
# at the next run.
TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class InvoiceMailSchedule:
    @classmethod
    def validate_time(cls, value: str):
        if not TIME_PATTERN.match(str(value)):
            raise ValidationError(
                "Bitte die Uhrzeit im Format HH:MM angeben, z. B. 07:00."
            )

    @classmethod
    def parse_time(cls, value: str) -> datetime.time:
        hour, minute = str(value).split(":")
        return datetime.time(hour=int(hour), minute=int(minute))

    @classmethod
    def get_send_time(cls, cache: dict) -> datetime.time:
        return cls.parse_time(
            get_parameter_value(key=ParameterKeys.INVOICE_MAIL_SEND_TIME, cache=cache)
        )

    @classmethod
    def get_send_day(cls, cache: dict) -> int:
        """The day of the month (1-based) from which the automatic mails go out."""
        return 1 + int(
            get_parameter_value(key=ParameterKeys.INVOICE_MAIL_SEND_DAY, cache=cache)
        )

    @classmethod
    def is_send_enabled(cls, cache: dict) -> bool:
        return bool(
            get_parameter_value(
                key=ParameterKeys.INVOICE_MAIL_SEND_ENABLED, cache=cache
            )
        )

    @classmethod
    def is_due(
        cls,
        reference_date: datetime.date,
        now: datetime.datetime,
        cache: dict,
    ) -> bool:
        if not cls.is_send_enabled(cache=cache):
            return False
        if reference_date.day < cls.get_send_day(cache=cache):
            return False
        return now.time() >= cls.get_send_time(cache=cache)
