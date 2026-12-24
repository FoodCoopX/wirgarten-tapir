from tapir.deliveries.config import (
    DELIVERY_DONATION_MODE_ALWAYS_POSSIBLE,
    DELIVERY_DONATION_MODE_ONLY_AFTER_JOKERS,
)
from tapir.deliveries.services.joker_explanation_settings_builder import (
    JokerExplanationSettingsBuilder,
)
from tapir.wirgarten.constants import NO_DELIVERY, WEEKLY
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import ProductTypeFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestBuildSettings(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_buildSettings_default_returnsUnlimitedJokersWithCredits(self):
        ProductTypeFactory.create(delivery_cycle=WEEKLY[0], is_affected_by_jokers=True)

        result = JokerExplanationSettingsBuilder.build_settings(cache={})

        self.assertEqual(
            {
                "joker_credits_enabled": True,
                "donations_only_after_jokers": False,
                "limited_to_product_types": [],
            },
            result,
        )

    def test_buildSettings_jokersGiveNoCredits_creditsNotEnabled(self):
        self._set_parameter(key=ParameterKeys.JOKERS_CREATE_MEMBER_CREDITS, value=False)

        result = JokerExplanationSettingsBuilder.build_settings(cache={})

        self.assertFalse(result["joker_credits_enabled"])

    def test_buildSettings_donationsOnlyPossibleAfterJokers_returnsDonationsOnlyAfterJokers(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.DELIVERY_DONATION_MODE,
            value=DELIVERY_DONATION_MODE_ONLY_AFTER_JOKERS,
        )

        result = JokerExplanationSettingsBuilder.build_settings(cache={})

        self.assertTrue(result["donations_only_after_jokers"])

    def test_buildSettings_donationsOnlyPossibleAfterJokersButJokersDisabled_donationsNotLimited(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.DELIVERY_DONATION_MODE,
            value=DELIVERY_DONATION_MODE_ONLY_AFTER_JOKERS,
        )
        self._set_parameter(key=ParameterKeys.JOKERS_ENABLED, value=False)

        result = JokerExplanationSettingsBuilder.build_settings(cache={})

        self.assertFalse(result["donations_only_after_jokers"])

    def test_buildSettings_donationsAlwaysPossible_donationsNotLimited(self):
        self._set_parameter(
            key=ParameterKeys.DELIVERY_DONATION_MODE,
            value=DELIVERY_DONATION_MODE_ALWAYS_POSSIBLE,
        )

        result = JokerExplanationSettingsBuilder.build_settings(cache={})

        self.assertFalse(result["donations_only_after_jokers"])

    def test_buildSettings_someDeliveredProductTypesNotAffectedByJokers_returnsSortedNamesOfAffectedProductTypes(
        self,
    ):
        for name, is_affected_by_jokers in [
            ("Ernteanteil", True),
            ("Brotanteil", True),
            ("Eieranteil", False),
        ]:
            ProductTypeFactory.create(
                name=name,
                delivery_cycle=WEEKLY[0],
                is_affected_by_jokers=is_affected_by_jokers,
            )

        result = JokerExplanationSettingsBuilder.build_settings(cache={})

        self.assertEqual(
            ["Brotanteil", "Ernteanteil"], result["limited_to_product_types"]
        )

    def test_buildSettings_onlyProductTypeWithoutDeliveryNotAffectedByJokers_returnsNoLimitation(
        self,
    ):
        ProductTypeFactory.create(delivery_cycle=WEEKLY[0], is_affected_by_jokers=True)
        ProductTypeFactory.create(
            delivery_cycle=NO_DELIVERY[0], is_affected_by_jokers=False
        )

        result = JokerExplanationSettingsBuilder.build_settings(cache={})

        self.assertEqual([], result["limited_to_product_types"])
