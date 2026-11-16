import datetime

from django.core.exceptions import ValidationError

from tapir.bidding_round.config import BIDDING_ROUND_PROCEDURE_BID_RANGE
from tapir.bidding_round.services.bidding_round_validator import BiddingRoundValidator
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestValidateCreation(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_validateCreation_startAfterEnd_raisesValidationError(self):
        end_at = get_now(cache={})

        with self.assertRaisesMessage(
            ValidationError, "Das Startdatum darf nicht nach dem Enddatum liegen."
        ):
            BiddingRoundValidator.validate_creation(
                end_at=end_at, start_at=end_at + datetime.timedelta(hours=1)
            )

    def test_validateCreation_bidRangeWithThreeLevels_raisesValidationError(self):
        with self.assertRaisesMessage(
            ValidationError,
            "Das Verfahren mit Gebotsspanne verwendet immer zwei Gebotsstufen.",
        ):
            BiddingRoundValidator.validate_creation(
                end_at=get_now(cache={}),
                bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE,
                bid_levels=3,
            )

    def test_validateCreation_unknownProcedure_raisesValidationError(self):
        with self.assertRaisesMessage(ValidationError, "Unbekanntes Verfahren."):
            BiddingRoundValidator.validate_creation(
                end_at=get_now(cache={}),
                bidding_procedure="unknown",
                bid_levels=1,
            )

    def test_validateCreation_default_returnsNone(self):
        end_at = get_now(cache={})

        self.assertIsNone(
            BiddingRoundValidator.validate_creation(
                end_at=end_at, start_at=end_at - datetime.timedelta(hours=1)
            )
        )
