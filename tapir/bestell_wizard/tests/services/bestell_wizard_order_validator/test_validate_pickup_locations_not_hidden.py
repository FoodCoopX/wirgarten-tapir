from unittest.mock import MagicMock, patch

from django.core.exceptions import ValidationError

from tapir.bestell_wizard.services.bestell_wizard_order_validator import (
    BestellWizardOrderValidator,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.tests.factories import PickupLocationFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestValidatePickupLocationsNotHidden(TapirUnitTest):
    @patch.object(TapirCache, "get_pickup_location_by_id", autospec=True)
    def test_validatePickupLocationsNotHidden_noLocationHidden_doesNotRaise(
        self, mock_get_pickup_location_by_id: MagicMock
    ):
        mock_get_pickup_location_by_id.side_effect = (
            lambda cache, pickup_location_id: PickupLocationFactory.build(
                id=pickup_location_id, hidden_in_bestell_wizard=False
            )
        )

        BestellWizardOrderValidator.validate_pickup_locations_not_hidden(
            pickup_location_ids=["location_1", "location_2"], cache={}
        )

    @patch.object(TapirCache, "get_pickup_location_by_id", autospec=True)
    def test_validatePickupLocationsNotHidden_oneLocationHidden_raisesError(
        self, mock_get_pickup_location_by_id: MagicMock
    ):
        mock_get_pickup_location_by_id.side_effect = (
            lambda cache, pickup_location_id: PickupLocationFactory.build(
                id=pickup_location_id,
                hidden_in_bestell_wizard=pickup_location_id == "location_2",
            )
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Dieser Abholort kann im BestellWizard nicht ausgewählt werden.",
        ):
            BestellWizardOrderValidator.validate_pickup_locations_not_hidden(
                pickup_location_ids=["location_1", "location_2"], cache={}
            )
