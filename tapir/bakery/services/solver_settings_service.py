from dataclasses import dataclass

from django.db import transaction

from tapir.configuration.models import TapirParameter
from tapir.configuration.parameter import get_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys

# The solver preview waits for the result inside the request; here, not in
# the solver package, which needs ortools.
PREVIEW_TIME_LIMIT_SECONDS = 60


@dataclass
class SolverSettings:
    # Members without favourites get assumed ones, see
    # tapir.bakery.solver.preferences.extrapolate_preferences.
    extrapolate_preferences: bool
    # From which share of a pickup location's members with favourites on.
    extrapolation_threshold_percent: int
    # 0: the breads are shared out by favourites only. 100: every pickup
    # location gets them in the ratio of the totals first. See build_model.
    even_distribution_weight: int


class SolverSettingsService:
    KEYS = {
        "extrapolate_preferences": ParameterKeys.BAKERY_SOLVER_EXTRAPOLATE_PREFERENCES,
        "extrapolation_threshold_percent": ParameterKeys.BAKERY_SOLVER_EXTRAPOLATION_THRESHOLD_PERCENT,
        "even_distribution_weight": ParameterKeys.BAKERY_SOLVER_EVEN_DISTRIBUTION_WEIGHT,
    }

    @classmethod
    def get_settings(cls, cache: dict) -> SolverSettings:
        return SolverSettings(
            **{
                field: get_parameter_value(key, cache=cache)
                for field, key in cls.KEYS.items()
            }
        )

    @classmethod
    def save_settings(cls, settings: SolverSettings):
        with transaction.atomic():
            for field, key in cls.KEYS.items():
                TapirParameter.objects.filter(pk=key).update(
                    value=str(getattr(settings, field))
                )
