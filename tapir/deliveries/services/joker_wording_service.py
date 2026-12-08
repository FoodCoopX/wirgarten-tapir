import json
from dataclasses import asdict, dataclass

from tapir.configuration.parameter import get_parameter_value
from tapir.deliveries.config import JOKER_TERM_JOKER, JOKER_TERM_PAUSE
from tapir.wirgarten.parameter_keys import ParameterKeys


@dataclass(frozen=True)
class JokerWording:
    singular: str
    plural: str
    infinitive: str
    participle: str


class JokerWordingService:
    WORDINGS = {
        JOKER_TERM_JOKER: JokerWording(
            singular="Joker",
            plural="Joker",
            infinitive="einsetzen",
            participle="eingesetzt",
        ),
        JOKER_TERM_PAUSE: JokerWording(
            singular="Pause",
            plural="Pausen",
            infinitive="einlegen",
            participle="eingelegt",
        ),
    }

    @classmethod
    def get_wording(cls, cache: dict) -> JokerWording:
        return cls.WORDINGS[
            get_parameter_value(key=ParameterKeys.JOKERS_TERM, cache=cache)
        ]

    @classmethod
    def get_wording_as_json(cls, cache: dict) -> str:
        return json.dumps(asdict(cls.get_wording(cache=cache)))
