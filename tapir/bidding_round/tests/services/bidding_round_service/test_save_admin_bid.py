import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.bidding_round.config import BIDDING_ROUND_STATUS_ACTIVE
from tapir.bidding_round.services.bid_input import BidInput
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.tests.factories import (
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestSaveAdminBid(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def _create_active_round(self):
        bidding_round = BiddingRoundFactory.create(
            status=BIDDING_ROUND_STATUS_ACTIVE,
            start_at=get_now(cache={}) - datetime.timedelta(hours=1),
            end_at=get_now(cache={}) + datetime.timedelta(days=1),
            growing_period=GrowingPeriodFactory.create(),
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("90.00"),
            min_amount=Decimal("70.00"),
        )
        return bidding_round, product

    def test_saveAdminBid_default_createsBidWithAmounts(self):
        bidding_round, product = self._create_active_round()
        member = MemberFactory.create()

        bid = BiddingRoundService.save_admin_bid(
            bidding_round=bidding_round,
            member=member,
            bid_input=BidInput(
                product_id=product.id, quantity=1, amount_1=Decimal("70.00")
            ),
            entered_by_admin=True,
            admin_confirmed=True,
            cache={},
        )

        self.assertTrue(bid.entered_by_admin)
        self.assertIsNotNone(bid.admin_confirmed)
        self.assertEqual(Decimal("70.00"), bid.amount_1)

    def test_saveAdminBid_afterContracts_raisesValidationError(self):
        bidding_round, product = self._create_active_round()
        member = MemberFactory.create()
        bidding_round.contracts_created_at = get_now(cache={})
        bidding_round.save()

        with self.assertRaisesMessage(
            ValidationError,
            "Gebote können nach der Vertragserzeugung nicht mehr geändert werden.",
        ):
            BiddingRoundService.save_admin_bid(
                bidding_round=bidding_round,
                member=member,
                bid_input=BidInput(
                    product_id=product.id, quantity=1, amount_1=Decimal("70.00")
                ),
                cache={},
            )

    def test_saveAdminBid_afterAverageLocked_raisesValidationError(self):
        bidding_round, product = self._create_active_round()
        bidding_round.average_bid_locked_at = get_now(cache={})
        bidding_round.save()
        member = MemberFactory.create()

        with self.assertRaisesMessage(
            ValidationError,
            "Gebote können nach dem Festsetzen des Solidaritätsfaktors nicht mehr geändert werden.",
        ):
            BiddingRoundService.save_admin_bid(
                bidding_round=bidding_round,
                member=member,
                bid_input=BidInput(
                    product_id=product.id, quantity=1, amount_1=Decimal("70.00")
                ),
                cache={},
            )
