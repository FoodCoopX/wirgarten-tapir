from tapir.bidding_round.services.bidding_round_view_service import (
    BiddingRoundViewService,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestBuildTexts(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        cls.texts = BiddingRoundViewService.build_texts(cache={})

    def test_buildTexts_default_removedUnusedTextsAreAbsent(self):
        self.assertEqual("Zwischenstand", self.texts["status_title"])
        self.assertNotIn("status_explanation", self.texts)
        self.assertNotIn("submit_label", self.texts)
        self.assertNotIn("simple_explanation", self.texts["bid"])
        self.assertNotIn("yellow_label", self.texts["bid"])

    def test_buildTexts_default_containsShortHintTextsAndPlaceholders(self):
        self.assertIn("Wunsch", self.texts["bid"]["min_amount_hint"])
        self.assertIn("{min_amount}", self.texts["bid"]["min_amount_error"])
        self.assertIn("Orientierung", self.texts["bid"]["reference_value_hint"])

    def test_buildTexts_default_containsOrganizationLabelsAndPickupHint(self):
        self.assertIn("Endbeträge", self.texts["price_note"])
        self.assertIn("Gebotsabgabe", self.texts["pickup_location_hint"])
        self.assertIn("Abholort", self.texts["pickup_location_hint"])
        self.assertIn("Anteilsgröße", self.texts["pickup_location_hint"])
        self.assertEqual("Gebot anpassen", self.texts["edit_bid_label"])
        self.assertEqual("Lieferzuschlag", self.texts["delivery_charge_label"])
        self.assertEqual("Vereinsmitgliedschaft", self.texts["membership_label"])
        self.assertEqual("Richtwert", self.texts["bid"]["reference_value_label"])
