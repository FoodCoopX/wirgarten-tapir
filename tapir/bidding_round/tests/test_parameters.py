from tapir.configuration.models import TapirParameter
from tapir.configuration.parameter import get_parameter_meta
from tapir.wirgarten.constants import ParameterCategory
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestParameterDefinitions(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_importDefinitions_biddingRoundDefinitionsAreConsistent(self):
        keys = [
            getattr(ParameterKeys, name)
            for name in dir(ParameterKeys)
            if name.startswith("BIDDING_ROUND_")
        ]
        parameters = {
            parameter.key: parameter for parameter in TapirParameter.objects.all()
        }

        for key in keys:
            self.assertIn(key, parameters, msg=f"Missing parameter definition: {key}")
            meta = get_parameter_meta(key)
            if key == ParameterKeys.BIDDING_ROUND_ENABLED:
                self.assertIsNone(meta.show_only_when)
            else:
                self.assertIsNotNone(meta.show_only_when)

        self.assertFalse(parameters[ParameterKeys.BIDDING_ROUND_ENABLED].get_value())
        self.assertTrue(parameters[ParameterKeys.BIDDING_ROUND_URL_ENABLED].get_value())

        priorities = [
            parameter.order_priority
            for parameter in parameters.values()
            if parameter.category == ParameterCategory.BIDDING_ROUND
        ]
        self.assertEqual(len(priorities), len(set(priorities)))
