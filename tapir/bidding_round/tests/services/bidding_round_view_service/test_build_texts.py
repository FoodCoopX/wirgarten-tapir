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

    def test_buildTexts_default_statusExplanationUsesNewLabels(self):
        self.assertEqual("Zwischenstand", self.texts["status_title"])
        self.assertIn("Jahresbudget gedeckt", self.texts["status_explanation"])
        self.assertIn("Ernteanteile vergeben", self.texts["status_explanation"])
        self.assertNotIn("Deckung", self.texts["status_explanation"])
        self.assertNotIn("Auslastung", self.texts["status_explanation"])

    def test_buildTexts_default_containsPlaceholderTexts(self):
        self.assertIn("{min_amount}", self.texts["bid"]["min_amount_hint"])
        self.assertIn("{min_total}", self.texts["bid"]["min_amount_hint"])
        self.assertIn("{min_amount}", self.texts["bid"]["min_amount_error"])
        self.assertIn("{reference_value}", self.texts["bid"]["reference_value_hint"])

    def test_buildTexts_default_containsOrganizationLabels(self):
        self.assertIn("Endbeträge", self.texts["price_note"])
        self.assertIn("Abholort", self.texts["pickup_location_hint"])
        self.assertEqual("Gebot anpassen", self.texts["edit_bid_label"])
        self.assertEqual("Lieferzuschlag", self.texts["delivery_charge_label"])
        self.assertEqual("Vereinsmitgliedschaft", self.texts["membership_label"])
        self.assertEqual("Richtwert", self.texts["bid"]["reference_value_label"])

    def test_buildTexts_default_containsChangeBeforeBidHint(self):
        hint = self.texts["bid"]["change_before_bid_hint"]

        self.assertIn("Gebotsabgabe", hint)
        self.assertIn("Abholort", hint)
        self.assertIn("Anteilsgröße", hint)
