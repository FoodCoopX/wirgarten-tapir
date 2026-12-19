import datetime

from dateutil.relativedelta import relativedelta

from tapir.configuration.parameter import get_parameter_value
from tapir.core.config import (
    NOTICE_PERIOD_END_OF_MONTH,
    NOTICE_PERIOD_END_OF_QUARTER,
    NOTICE_PERIOD_END_OF_YEAR,
)
from tapir.wirgarten.parameter_keys import ParameterKeys


class OrganisationExitDateCalculator:
    @classmethod
    def get_exit_date(
        cls, cancellation_date: datetime.date, cache: dict
    ) -> datetime.date:
        notice_period_months = get_parameter_value(
            ParameterKeys.ORGANISATION_NOTICE_PERIOD_MONTHS, cache=cache
        )
        end_of = get_parameter_value(
            ParameterKeys.ORGANISATION_NOTICE_PERIOD_END_OF, cache=cache
        )

        notice_period_end = cancellation_date + relativedelta(
            months=notice_period_months
        )
        return cls._get_end_of_period(date=notice_period_end, end_of=end_of)

    @staticmethod
    def _get_end_of_period(date: datetime.date, end_of: str) -> datetime.date:
        if end_of == NOTICE_PERIOD_END_OF_MONTH:
            months_until_period_end = 0
        elif end_of == NOTICE_PERIOD_END_OF_QUARTER:
            months_until_period_end = (3 - date.month % 3) % 3
        elif end_of == NOTICE_PERIOD_END_OF_YEAR:
            months_until_period_end = 12 - date.month
        else:
            raise ValueError(f"Unknown notice period end: {end_of}")

        return date + relativedelta(months=months_until_period_end, day=31)
