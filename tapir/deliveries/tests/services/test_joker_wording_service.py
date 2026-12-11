import json

from tapir.deliveries.config import JOKER_TERM_PAUSE
from tapir.deliveries.services.joker_wording_service import (
    JokerWording,
    JokerWordingService,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestJokerWordingService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_getWording_default_returnsJokerEinsetzen(self):
        wording = JokerWordingService.get_wording(cache={})

        self.assertEqual(
            JokerWording(
                singular="Joker",
                plural="Joker",
                infinitive="einsetzen",
                participle="eingesetzt",
            ),
            wording,
        )

    def test_getWording_termPause_returnsPauseEinlegen(self):
        self._set_parameter(ParameterKeys.JOKERS_TERM, JOKER_TERM_PAUSE)

        wording = JokerWordingService.get_wording(cache={})

        self.assertEqual(
            JokerWording(
                singular="Pause",
                plural="Pausen",
                infinitive="einlegen",
                participle="eingelegt",
            ),
            wording,
        )

    def test_getWordingAsJson_termPause_returnsAllFormsAsJson(self):
        self._set_parameter(ParameterKeys.JOKERS_TERM, JOKER_TERM_PAUSE)

        result = JokerWordingService.get_wording_as_json(cache={})

        self.assertEqual(
            {
                "singular": "Pause",
                "plural": "Pausen",
                "infinitive": "einlegen",
                "participle": "eingelegt",
            },
            json.loads(result),
        )
