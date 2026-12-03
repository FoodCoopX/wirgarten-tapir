import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.bidding_round.services.bidding_round_validator import BiddingRoundValidator
from tapir.bidding_round.tests.factories import BidFactory, BiddingRoundFactory
from tapir.bidding_round.tests.helpers import (
    add_round_price,
    build_config_changes,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import ProductTypeFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestValidateConfigChange(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_validateConfigChange_startAfterEnd_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create()
        changes = build_config_changes(
            bidding_round,
            start_at=bidding_round.end_at + datetime.timedelta(days=1),
        )

        with self.assertRaisesMessage(
            ValidationError, "Das Startdatum darf nicht nach dem Enddatum liegen."
        ):
            BiddingRoundValidator.validate_config_change(bidding_round, changes)

    def test_validateConfigChange_withoutBids_returnsNone(self):
        bidding_round = BiddingRoundFactory.create()
        changes = build_config_changes(bidding_round, target_amount_per_year=None)

        self.assertIsNone(
            BiddingRoundValidator.validate_config_change(bidding_round, changes)
        )

    def test_validateConfigChange_withBidsAndUnchangedValues_returnsNone(self):
        bidding_round = BiddingRoundFactory.create()
        add_round_price(bidding_round)
        BidFactory.create(round=bidding_round)
        changes = build_config_changes(bidding_round, name="Neuer Name")

        self.assertIsNone(
            BiddingRoundValidator.validate_config_change(bidding_round, changes)
        )

    def test_validateConfigChange_withBidsAndNewProductType_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create()
        add_round_price(bidding_round)
        BidFactory.create(round=bidding_round)
        changes = build_config_changes(
            bidding_round, product_type_id=ProductTypeFactory.create().id
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Produktanteil und die Werte der Beitragsrunde können nur geändert werden, solange noch keine Gebote abgegeben wurden.",
        ):
            BiddingRoundValidator.validate_config_change(bidding_round, changes)

    def test_validateConfigChange_withBidsAndNewTargetAmount_raisesValidationError(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        add_round_price(bidding_round)
        BidFactory.create(round=bidding_round)
        changes = build_config_changes(
            bidding_round, target_amount_per_year=Decimal("2000.00")
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Produktanteil und die Werte der Beitragsrunde können nur geändert werden, solange noch keine Gebote abgegeben wurden.",
        ):
            BiddingRoundValidator.validate_config_change(bidding_round, changes)
