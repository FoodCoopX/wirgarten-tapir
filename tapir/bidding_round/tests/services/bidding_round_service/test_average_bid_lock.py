import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.bidding_round.config import (
    BIDDING_ROUND_STATUS_ACTIVE,
    BIDDING_ROUND_STATUS_CLOSED,
)
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.tests.factories import (
    BidFactory,
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    ProductFactory,
    ProductPriceFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestAverageBidLock(TapirIntegrationTest):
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

    def test_lockAndUnlockAverageBid_default_updatesTheRound(self):
        bidding_round, _product = self._create_active_round()
        bidding_round.status = BIDDING_ROUND_STATUS_CLOSED
        bidding_round.save()

        BiddingRoundService.lock_average_bid(
            bidding_round,
            position=50,
            surcharge_percent=10,
            surcharge_on_bids=True,
            surcharge_on_average=False,
            cache={},
        )
        bidding_round.refresh_from_db()

        self.assertIsNotNone(bidding_round.average_bid_locked_at)
        self.assertEqual(Decimal("50.00"), bidding_round.locked_bid_range_position)
        self.assertEqual(Decimal("10.00"), bidding_round.locked_surcharge_percent)
        self.assertTrue(bidding_round.locked_surcharge_on_bids)

        with self.assertRaises(ValidationError):
            BiddingRoundService.lock_average_bid(
                bidding_round, 50, 0, False, False, cache={}
            )

        BiddingRoundService.unlock_average_bid(bidding_round, cache={})
        bidding_round.refresh_from_db()
        self.assertIsNone(bidding_round.average_bid_locked_at)
        self.assertIsNone(bidding_round.locked_bid_range_position)

    def test_lockAverageBid_whenActive_raisesValidationError(self):
        bidding_round, _product = self._create_active_round()

        with self.assertRaisesMessage(
            ValidationError,
            "Das durchschnittliche Gebot kann erst nach Ende der Beitragsrunde fixiert werden.",
        ):
            BiddingRoundService.lock_average_bid(
                bidding_round, 50, 0, False, False, cache={}
            )

    def test_unlockAverageBid_afterContractsWereCreated_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create(
            contracts_created_at=get_now(cache={})
        )
        bidding_round.average_bid_locked_at = get_now(cache={})
        bidding_round.save()

        with self.assertRaisesMessage(
            ValidationError,
            "Das durchschnittliche Gebot kann nach der Vertragserzeugung nicht mehr freigegeben werden.",
        ):
            BiddingRoundService.unlock_average_bid(bidding_round, cache={})

    def test_lockAverageBid_default_freezesTheDerivedReferenceValue(self):
        bidding_round, product = self._create_active_round()
        bidding_round.status = BIDDING_ROUND_STATUS_CLOSED
        bidding_round.save()
        ProductPriceFactory.create(
            product=product,
            price=Decimal("120.00"),
            size=Decimal("1.5000"),
            valid_from=bidding_round.growing_period.start_date,
        )
        price = bidding_round.prices.get(product=product)

        BiddingRoundService.lock_average_bid(
            bidding_round,
            position=50,
            surcharge_percent=0,
            surcharge_on_bids=False,
            surcharge_on_average=False,
            cache={},
        )

        price.refresh_from_db()
        self.assertEqual(Decimal("80.00"), price.reference_value)

    def test_lockAverageBid_withRounding_roundsUpAndStoresStep(self):
        bidding_round, product = self._create_active_round()
        bidding_round.status = BIDDING_ROUND_STATUS_CLOSED
        bidding_round.save()
        BidFactory.create(
            round=bidding_round,
            product=product,
            quantity=1,
            amount_1=Decimal("70.10"),
        )

        BiddingRoundService.lock_average_bid(
            bidding_round,
            position=50,
            surcharge_percent=0,
            surcharge_on_bids=False,
            surcharge_on_average=False,
            average_bid_rounding=Decimal("1.00"),
            cache={},
        )
        bidding_round.refresh_from_db()

        self.assertEqual(Decimal("1.00"), bidding_round.locked_average_bid_rounding)
        self.assertEqual(
            Decimal("71.00"),
            bidding_round.locked_bidder_average_per_share_per_month,
        )

    def test_lockAverageBid_withoutBids_usesReferenceValueWithoutRounding(self):
        bidding_round, _product = self._create_active_round()
        bidding_round.status = BIDDING_ROUND_STATUS_CLOSED
        bidding_round.save()

        BiddingRoundService.lock_average_bid(
            bidding_round,
            position=50,
            surcharge_percent=10,
            surcharge_on_bids=True,
            surcharge_on_average=True,
            average_bid_rounding=Decimal("1.00"),
            cache={},
        )
        bidding_round.refresh_from_db()

        self.assertEqual(Decimal("0.00"), bidding_round.locked_average_bid_rounding)
        self.assertEqual(
            Decimal("90.00"),
            bidding_round.locked_bidder_average_per_share_per_month,
        )

    def test_unlockAverageBid_default_resetsTheRounding(self):
        bidding_round, product = self._create_active_round()
        bidding_round.status = BIDDING_ROUND_STATUS_CLOSED
        bidding_round.save()
        BidFactory.create(
            round=bidding_round,
            product=product,
            quantity=1,
            amount_1=Decimal("70.10"),
        )
        BiddingRoundService.lock_average_bid(
            bidding_round,
            position=50,
            surcharge_percent=0,
            surcharge_on_bids=False,
            surcharge_on_average=False,
            average_bid_rounding=Decimal("0.50"),
            cache={},
        )

        BiddingRoundService.unlock_average_bid(bidding_round, cache={})
        bidding_round.refresh_from_db()

        self.assertEqual(Decimal("0.00"), bidding_round.locked_average_bid_rounding)

    def test_lockAverageBid_roundingBelowTheMinimum_raisesValidationError(self):
        bidding_round, _product = self._create_active_round()
        bidding_round.status = BIDDING_ROUND_STATUS_CLOSED
        bidding_round.save()

        with self.assertRaisesMessage(
            ValidationError,
            "Die Rundungsstufe muss zwischen 0 und 1 Euro liegen.",
        ):
            BiddingRoundService.lock_average_bid(
                bidding_round,
                position=50,
                surcharge_percent=0,
                surcharge_on_bids=False,
                surcharge_on_average=False,
                average_bid_rounding=Decimal("-1.00"),
                cache={},
            )

    def test_lockAverageBid_roundingAboveTheMaximum_raisesValidationError(self):
        bidding_round, _product = self._create_active_round()
        bidding_round.status = BIDDING_ROUND_STATUS_CLOSED
        bidding_round.save()

        with self.assertRaisesMessage(
            ValidationError,
            "Die Rundungsstufe muss zwischen 0 und 1 Euro liegen.",
        ):
            BiddingRoundService.lock_average_bid(
                bidding_round,
                position=50,
                surcharge_percent=0,
                surcharge_on_bids=False,
                surcharge_on_average=False,
                average_bid_rounding=Decimal("1.01"),
                cache={},
            )
