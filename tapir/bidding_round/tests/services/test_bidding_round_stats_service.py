import datetime
from decimal import Decimal
from unittest.mock import patch

from tapir.associations.tests.factories import (
    AssociationMembershipTypeFactory,
    AssociationMembershipTypePriceFactory,
)
from tapir.bidding_round.config import (
    BIDDING_ROUND_PROCEDURE_BID_RANGE,
    BIDDING_ROUND_PROCEDURE_SIMPLE,
)
from tapir.bidding_round.services.bidding_round_delivery_charge_service import (
    BiddingRoundDeliveryChargeService,
)
from tapir.bidding_round.models import BiddingRoundCreatedSubscription
from tapir.bidding_round.services.bidding_round_stats_service import (
    BiddingRoundStatsService,
)
from tapir.bidding_round.tests.factories import (
    BidFactory,
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.subscriptions.services.automatic_subscription_renewal_service import (
    AutomaticSubscriptionRenewalService,
)
from tapir.configuration.models import TapirParameter
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    MemberPickupLocationFactory,
    PickupLocationCapabilityFactory,
    PickupLocationFactory,
    ProductCapacityFactory,
    ProductFactory,
    ProductPriceFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now, get_today


class TestBiddingRoundStatsService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def _add_prices_for_bids(self, bidding_round):
        for product_id in bidding_round.bids.values_list(
            "product_id", flat=True
        ).distinct():
            ProductPriceFactory.create(
                product_id=product_id,
                price=Decimal("80.00"),
                size=1,
                valid_from=bidding_round.growing_period.start_date,
            )

    def test_buildAdminEvaluation_default_sumsAmountsAndComputesCoverage(self):
        bidding_round = BiddingRoundFactory.create(
            target_amount_per_year=Decimal("1000.00")
        )
        for amount in (Decimal("50.00"), Decimal("100.00")):
            BidFactory.create(round=bidding_round, amount_1=amount)
        self._add_prices_for_bids(bidding_round)

        evaluation = BiddingRoundStatsService.build_admin_evaluation(
            bidding_round, cache={}
        )

        self.assertEqual("1800.00", evaluation["reached_per_year"])
        self.assertEqual("1000.00", evaluation["target_per_year"])
        self.assertEqual(180.0, evaluation["coverage_percent"])
        self.assertEqual(2, evaluation["bidder_count"])
        self.assertEqual("75.00", evaluation["bidder_average_per_month"])
        self.assertEqual(2, len(evaluation["bids"]))
        self.assertEqual(
            "600.00",
            next(
                row["amount_per_year"]
                for row in evaluation["bids"]
                if row["amount_per_month"] == "50.00"
            ),
        )

    def test_buildAdminEvaluation_withSeveralShares_multipliesAmountsByQuantity(
        self,
    ):
        bidding_round = BiddingRoundFactory.create(
            target_amount_per_year=Decimal("1000.00")
        )
        BidFactory.create(round=bidding_round, quantity=2, amount_1=Decimal("50.00"))
        self._add_prices_for_bids(bidding_round)

        evaluation = BiddingRoundStatsService.build_admin_evaluation(
            bidding_round, cache={}
        )

        self.assertEqual("1200.00", evaluation["reached_per_year"])
        self.assertEqual("100.00", evaluation["bidder_average_per_month"])
        self.assertEqual("100.00", evaluation["bids"][0]["amount_per_month"])
        self.assertEqual("1200.00", evaluation["bids"][0]["amount_per_year"])
        self.assertEqual(2, evaluation["bids"][0]["quantity"])

    def test_getCoveragePercent_withoutTarget_returnsZero(self):
        bidding_round = BiddingRoundFactory.create(target_amount_per_year=None)

        self.assertEqual(
            0.0, BiddingRoundStatsService.get_coverage_percent(bidding_round, cache={})
        )

    def test_getBidderAveragePerMonth_withoutBids_returnsZero(self):
        bidding_round = BiddingRoundFactory.create()

        self.assertEqual(
            Decimal("0"),
            BiddingRoundStatsService.get_bidder_average_per_month(
                bidding_round, cache={}
            ),
        )

    def test_getBidderAveragePerMonth_withoutBids_returnsReferenceValue(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("77.00"),
            size=Decimal("1"),
        )

        self.assertEqual(
            Decimal("77.00"),
            BiddingRoundStatsService.get_bidder_average_per_month(
                bidding_round, cache={}
            ),
        )

    def test_getProductSize_withoutRoundSize_usesTheProductPriceSize(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=None
        )
        ProductPriceFactory.create(
            product=product,
            price=Decimal("10.00"),
            size=Decimal("2.0000"),
            valid_from=bidding_round.growing_period.start_date,
        )

        self.assertEqual(
            Decimal("2.0000"),
            BiddingRoundStatsService.get_product_size(product, bidding_round, cache={}),
        )

    def test_getAmountForPosition_bidRange_interpolatesBetweenLevels(self):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE, bid_levels=2
        )
        bid = BidFactory.create(
            round=bidding_round,
            amount_1=Decimal("70.00"),
            amount_2=Decimal("90.00"),
        )

        for position, expected in (
            (Decimal("0"), Decimal("70.00")),
            (Decimal("25"), Decimal("75.00")),
            (Decimal("50"), Decimal("80.00")),
            (Decimal("75"), Decimal("85.00")),
            (Decimal("100"), Decimal("90.00")),
        ):
            self.assertEqual(
                expected,
                BiddingRoundStatsService.get_amount_for_position(bid, position),
            )

    def test_getAmountForPosition_bidRangeWithZeroGreen_keepsZero(self):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE, bid_levels=2
        )
        bid = BidFactory.create(
            round=bidding_round,
            amount_1=Decimal("0.00"),
            amount_2=Decimal("90.00"),
        )

        self.assertEqual(
            Decimal("0.00"),
            BiddingRoundStatsService.get_amount_for_position(bid, Decimal("0")),
        )
        self.assertEqual(
            Decimal("45.00"),
            BiddingRoundStatsService.get_amount_for_position(bid, Decimal("50")),
        )

    def test_getAmountForPosition_simpleWithOneLevel_repeatsTheAmount(self):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_SIMPLE, bid_levels=1
        )
        bid = BidFactory.create(round=bidding_round, amount_1=Decimal("80.00"))

        for position in (Decimal("0"), Decimal("50"), Decimal("100")):
            self.assertEqual(
                Decimal("80.00"),
                BiddingRoundStatsService.get_amount_for_position(bid, position),
            )

    def test_getAmountForPosition_simpleWithTwoLevels_snapsToTheLevel(self):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_SIMPLE, bid_levels=2
        )
        bid = BidFactory.create(
            round=bidding_round,
            amount_1=Decimal("80.00"),
            amount_2=Decimal("100.00"),
        )

        for position, expected in (
            (Decimal("0"), Decimal("80.00")),
            (Decimal("25"), Decimal("80.00")),
            (Decimal("50"), Decimal("100.00")),
            (Decimal("75"), Decimal("100.00")),
            (Decimal("100"), Decimal("100.00")),
        ):
            self.assertEqual(
                expected,
                BiddingRoundStatsService.get_amount_for_position(bid, position),
            )

    def test_getAmountForPosition_simpleWithThreeLevels_snapsToTheLevel(self):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_SIMPLE, bid_levels=3
        )
        bid = BidFactory.create(
            round=bidding_round,
            amount_1=Decimal("80.00"),
            amount_2=Decimal("90.00"),
            amount_3=Decimal("100.00"),
        )

        for position, expected in (
            (Decimal("0"), Decimal("80.00")),
            (Decimal("25"), Decimal("80.00")),
            (Decimal("50"), Decimal("90.00")),
            (Decimal("75"), Decimal("100.00")),
            (Decimal("100"), Decimal("100.00")),
        ):
            self.assertEqual(
                expected,
                BiddingRoundStatsService.get_amount_for_position(bid, position),
            )

    def test_clampPosition_belowMinimum_returnsMinimum(self):
        self.assertEqual(
            Decimal("0"), BiddingRoundStatsService.clamp_position(Decimal("-10"))
        )

    def test_clampPosition_inRange_keepsThePosition(self):
        self.assertEqual(
            Decimal("50"), BiddingRoundStatsService.clamp_position(Decimal("50"))
        )

    def test_clampPosition_aboveMaximum_returnsMaximum(self):
        self.assertEqual(
            Decimal("100"), BiddingRoundStatsService.clamp_position(Decimal("150"))
        )

    def test_getBidMonthlyAmount_withTwoShares_multipliesTheAmountByTheQuantity(self):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_SIMPLE, bid_levels=1
        )
        bid = BidFactory.create(
            round=bidding_round, quantity=2, amount_1=Decimal("80.00")
        )

        self.assertEqual(
            Decimal("160.00"),
            BiddingRoundStatsService.get_bid_monthly_amount(bid, Decimal("0")),
        )

    def test_getRecommendedLevel_bidRange_returnsSecondLevelAndMiddlePosition(self):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE,
            bid_levels=2,
            target_amount_per_year=Decimal("1000.00"),
        )

        self.assertEqual(
            2, BiddingRoundStatsService.get_recommended_level(bidding_round, cache={})
        )
        self.assertEqual(
            Decimal("50"),
            BiddingRoundStatsService.get_default_position(bidding_round, cache={}),
        )

    def _create_three_level_round(self, amounts):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_SIMPLE,
            bid_levels=3,
            target_amount_per_year=Decimal("1000.00"),
        )
        BidFactory.create(
            round=bidding_round,
            amount_1=amounts[0],
            amount_2=amounts[1],
            amount_3=amounts[2],
        )
        return bidding_round

    def test_recommendedLevel_simpleWithThreeLevels_returnsSecondLevel(self):
        bidding_round = self._create_three_level_round(
            (Decimal("60.00"), Decimal("90.00"), Decimal("120.00"))
        )

        self.assertEqual(
            2, BiddingRoundStatsService.get_recommended_level(bidding_round, cache={})
        )
        self.assertEqual(
            Decimal("50"),
            BiddingRoundStatsService.get_default_position(bidding_round, cache={}),
        )

    def test_recommendedLevel_simpleWithThreeLevels_returnsThirdLevel(self):
        bidding_round = self._create_three_level_round(
            (Decimal("60.00"), Decimal("70.00"), Decimal("80.00"))
        )

        self.assertEqual(
            3, BiddingRoundStatsService.get_recommended_level(bidding_round, cache={})
        )
        self.assertEqual(
            Decimal("100"),
            BiddingRoundStatsService.get_default_position(bidding_round, cache={}),
        )

    def test_recommendedLevel_simpleWithThreeLevels_returnsFirstLevel(self):
        bidding_round = self._create_three_level_round(
            (Decimal("100.00"), Decimal("110.00"), Decimal("120.00"))
        )

        self.assertEqual(
            1, BiddingRoundStatsService.get_recommended_level(bidding_round, cache={})
        )
        self.assertEqual(
            Decimal("0"),
            BiddingRoundStatsService.get_default_position(bidding_round, cache={}),
        )

    def test_buildLevelsEvaluation_bidRange_includesGreenAndRed(self):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE,
            bid_levels=2,
            target_amount_per_year=Decimal("1000.00"),
        )
        BidFactory.create(
            round=bidding_round,
            amount_1=Decimal("60.00"),
            amount_2=Decimal("120.00"),
        )

        levels = BiddingRoundStatsService.build_levels_evaluation(
            bidding_round, cache={}
        )

        self.assertEqual({"green", "red"}, set(levels))
        self.assertEqual("red", levels["green"]["coverage_status"])
        self.assertEqual("green", levels["red"]["coverage_status"])

    def test_buildLevelsEvaluation_simpleWithThreeLevels_usesLevelPositions(self):
        bidding_round = self._create_three_level_round(
            (Decimal("60.00"), Decimal("90.00"), Decimal("120.00"))
        )

        levels = BiddingRoundStatsService.build_levels_evaluation(
            bidding_round, cache={}
        )

        self.assertEqual(72.0, levels["green"]["coverage_percent"])
        self.assertEqual(108.0, levels["yellow"]["coverage_percent"])
        self.assertEqual(144.0, levels["red"]["coverage_percent"])

    def test_buildPublicEvaluation_withSeveralShares_countsQuantity(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=1
        )
        ProductPriceFactory.create(product=product, size=1)
        ProductCapacityFactory.create(
            period=bidding_round.growing_period,
            product_type=bidding_round.product_type,
            capacity=4,
        )
        BidFactory.create(
            round=bidding_round,
            product=product,
            quantity=2,
            amount_1=Decimal("80.00"),
        )

        evaluation = BiddingRoundStatsService.build_public_evaluation(
            bidding_round, cache={}
        )

        self.assertEqual(Decimal("2"), Decimal(evaluation["current_shares"]))
        self.assertEqual(50.0, evaluation["utilization_percent"])

    def test_buildPublicEvaluation_severalProducts_bidderAverageFactorUsesCatalogPrices(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        cheap_product = ProductFactory.create(type=bidding_round.product_type)
        pricey_product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=cheap_product, size=1
        )
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=pricey_product, size=2
        )
        ProductPriceFactory.create(
            product=cheap_product, size=1, price=Decimal("50.00")
        )
        ProductPriceFactory.create(
            product=pricey_product, size=2, price=Decimal("100.00")
        )
        BidFactory.create(
            round=bidding_round,
            product=cheap_product,
            amount_1=Decimal("60.00"),
        )
        BidFactory.create(
            round=bidding_round,
            product=pricey_product,
            amount_1=Decimal("90.00"),
        )

        evaluation = BiddingRoundStatsService.build_public_evaluation(
            bidding_round, cache={}
        )

        self.assertEqual("75.00", evaluation["bidder_average_per_month"])
        # (60 + 90) / (50 + 100) = 150 / 150 = 1.00: the share sizes do not matter.
        self.assertEqual("1.0000", evaluation["bidder_average_factor"])

    def test_buildPublicEvaluation_withQuantities_weightsTheFactorByQuantity(self):
        bidding_round = BiddingRoundFactory.create()
        cheap_product = ProductFactory.create(type=bidding_round.product_type)
        pricey_product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=cheap_product, size=1
        )
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=pricey_product, size=2
        )
        ProductPriceFactory.create(
            product=cheap_product, size=1, price=Decimal("100.00")
        )
        ProductPriceFactory.create(
            product=pricey_product, size=2, price=Decimal("200.00")
        )
        BidFactory.create(
            round=bidding_round,
            product=cheap_product,
            quantity=2,
            amount_1=Decimal("100.00"),
        )
        BidFactory.create(
            round=bidding_round,
            product=pricey_product,
            quantity=1,
            amount_1=Decimal("150.00"),
        )

        evaluation = BiddingRoundStatsService.build_public_evaluation(
            bidding_round, cache={}
        )

        # (100 × 2 + 150 × 1) / (100 × 2 + 200 × 1) = 350 / 400 = 0.875.
        self.assertEqual("0.8750", evaluation["bidder_average_factor"])

    def test_buildPublicEvaluation_simpleRound_usesLowestAndHighestAmountMidpoint(
        self,
    ):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_SIMPLE,
            bid_levels=3,
            target_amount_per_year=Decimal("1000.00"),
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=1
        )
        ProductPriceFactory.create(product=product, size=1, price=Decimal("100.00"))
        BidFactory.create(
            round=bidding_round,
            product=product,
            amount_1=Decimal("60.00"),
            amount_2=Decimal("80.00"),
            amount_3=Decimal("120.00"),
        )

        evaluation = BiddingRoundStatsService.build_public_evaluation(
            bidding_round, cache={}
        )

        # Midpoint 90 of the lowest and highest amount against a catalog price of 100.
        self.assertEqual("0.9000", evaluation["bidder_average_factor"])

    def test_getPublicBidderAverageFactor_withoutBids_returnsNeutralFactor(self):
        bidding_round = BiddingRoundFactory.create()

        self.assertEqual(
            Decimal("1"),
            BiddingRoundStatsService.get_public_bidder_average_factor(
                bidding_round, cache={}
            ),
        )

    def test_getPublicBidderAverageFactor_withBids_onlyCountsTheCatalogPrices(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("77.00"),
            size=Decimal("1"),
        )
        BidFactory.create(
            round=bidding_round, product=product, amount_1=Decimal("84.70")
        )

        self.assertEqual(
            Decimal("1.1000"),
            BiddingRoundStatsService.get_public_bidder_average_factor(
                bidding_round, cache={}
            ),
        )

    def test_buildCurrentFinancing_withoutBids_usesReferenceValueForBothAverages(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("77.00"),
            size=Decimal("1"),
        )
        ProductCapacityFactory.create(
            period=bidding_round.growing_period,
            product_type=bidding_round.product_type,
            capacity=10,
        )

        financing = BiddingRoundStatsService.build_current_financing(
            bidding_round, cache={}
        )

        self.assertEqual(Decimal("77.00"), financing["bidder_average_per_month"])
        self.assertEqual(Decimal("77.00"), financing["average_per_share_per_month"])

    def test_buildPublicEvaluation_withAutoRenewed_includesSharesInUtilization(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=1
        )
        ProductPriceFactory.create(product=product, size=1)
        ProductCapacityFactory.create(
            period=bidding_round.growing_period,
            product_type=bidding_round.product_type,
            capacity=4,
        )
        BidFactory.create(
            round=bidding_round, product=product, amount_1=Decimal("80.00")
        )
        auto_renewed_subscription = SubscriptionFactory.create(
            member=MemberFactory.create(),
            product=product,
            period=bidding_round.growing_period,
            quantity=1,
            start_date=bidding_round.growing_period.start_date,
            end_date=bidding_round.growing_period.end_date,
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={auto_renewed_subscription},
        ):
            evaluation = BiddingRoundStatsService.build_public_evaluation(
                bidding_round, cache={}
            )

        self.assertEqual(Decimal("2"), Decimal(evaluation["current_shares"]))
        self.assertEqual(50.0, evaluation["utilization_percent"])

    def test_buildPublicEvaluation_autoRenewedDisabled_excludesSharesFromUtilization(
        self,
    ):
        bidding_round = BiddingRoundFactory.create(include_auto_renewed=False)
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=1
        )
        ProductPriceFactory.create(product=product, size=1)
        ProductCapacityFactory.create(
            period=bidding_round.growing_period,
            product_type=bidding_round.product_type,
            capacity=4,
        )
        BidFactory.create(
            round=bidding_round, product=product, amount_1=Decimal("80.00")
        )
        auto_renewed_subscription = SubscriptionFactory.create(
            member=MemberFactory.create(),
            product=product,
            period=bidding_round.growing_period,
            quantity=1,
            start_date=bidding_round.growing_period.start_date,
            end_date=bidding_round.growing_period.end_date,
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={auto_renewed_subscription},
        ):
            evaluation = BiddingRoundStatsService.build_public_evaluation(
                bidding_round, cache={}
            )

        self.assertEqual(Decimal("1"), Decimal(evaluation["current_shares"]))
        self.assertEqual(25.0, evaluation["utilization_percent"])

    def test_buildPublicEvaluation_withExtraPositions_includesThemInCoverage(
        self,
    ):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        bidding_round = BiddingRoundFactory.create(
            target_amount_per_year=Decimal("1000.00")
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=1
        )
        ProductPriceFactory.create(product=product, size=1)
        membership_type = AssociationMembershipTypeFactory.create(
            order_in_bestell_wizard=-1
        )
        AssociationMembershipTypePriceFactory.create(
            type=membership_type,
            valid_from=bidding_round.growing_period.start_date,
            price=Decimal("5.00"),
        )
        pickup_location = PickupLocationFactory.create()
        member = MemberFactory.create()
        MemberPickupLocationFactory.create(
            member=member,
            pickup_location=pickup_location,
            valid_from=bidding_round.growing_period.start_date
            - datetime.timedelta(days=1),
        )
        BidFactory.create(
            round=bidding_round,
            member=member,
            product=product,
            amount_1=Decimal("80.00"),
        )

        with patch.object(
            BiddingRoundDeliveryChargeService,
            "get_yearly_delivery_charge",
            return_value=Decimal("12.00"),
        ):
            evaluation = BiddingRoundStatsService.build_public_evaluation(
                bidding_round, cache={}
            )

        # Bid 80 * 12 = 960; membership 5 * 12 = 60; delivery 12 -> 1032 / 1000.
        self.assertAlmostEqual(103.2, evaluation["coverage_percent"])
        self.assertEqual("green", evaluation["coverage_status"])

    def test_buildPublicEvaluation_unlockedRound_usesMidpointWithoutAutoJump(
        self,
    ):
        bidding_round = BiddingRoundFactory.create(
            target_amount_per_year=Decimal("1000.00"),
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE,
            bid_levels=2,
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=1
        )
        ProductPriceFactory.create(product=product, size=1, price=Decimal("100.00"))
        BidFactory.create(
            round=bidding_round,
            product=product,
            amount_1=Decimal("50.00"),
            amount_2=Decimal("100.00"),
        )

        evaluation = BiddingRoundStatsService.build_public_evaluation(
            bidding_round, cache={}
        )

        # Midpoint 75 * 12 = 900 / 1000 = 90 %; no jump to position 67.
        self.assertEqual(50.0, evaluation["bid_range_position"])
        self.assertAlmostEqual(90.0, evaluation["coverage_percent"])
        self.assertEqual("0.7500", evaluation["bidder_average_factor"])

    def test_buildPublicEvaluation_lockedRound_usesLockedPosition(self):
        bidding_round = BiddingRoundFactory.create(
            target_amount_per_year=Decimal("900.00"),
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE,
            bid_levels=2,
            average_bid_locked_at=get_now(cache={}),
            locked_bid_range_position=Decimal("80"),
            locked_surcharge_percent=Decimal("0"),
            locked_surcharge_on_bids=False,
            locked_surcharge_on_average=False,
            locked_bidder_average_factor=Decimal("1.1000"),
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=1
        )
        ProductPriceFactory.create(product=product, size=1)
        BidFactory.create(
            round=bidding_round,
            product=product,
            amount_1=Decimal("50.00"),
            amount_2=Decimal("100.00"),
        )

        evaluation = BiddingRoundStatsService.build_public_evaluation(
            bidding_round, cache={}
        )

        self.assertEqual(80.0, evaluation["bid_range_position"])
        self.assertAlmostEqual(120.0, evaluation["coverage_percent"])
        self.assertEqual("1.1000", evaluation["bidder_average_factor"])

    def test_buildPublicEvaluation_lockedSurchargeOnBids_usesUpliftedBidReached(
        self,
    ):
        bidding_round = BiddingRoundFactory.create(
            target_amount_per_year=Decimal("900.00"),
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE,
            bid_levels=2,
            average_bid_locked_at=get_now(cache={}),
            locked_bid_range_position=Decimal("50"),
            locked_surcharge_percent=Decimal("10"),
            locked_surcharge_on_bids=True,
            locked_surcharge_on_average=True,
            locked_bidder_average_factor=Decimal("1.1000"),
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=1
        )
        ProductPriceFactory.create(product=product, size=1)
        BidFactory.create(
            round=bidding_round,
            product=product,
            amount_1=Decimal("50.00"),
            amount_2=Decimal("100.00"),
        )

        evaluation = BiddingRoundStatsService.build_public_evaluation(
            bidding_round, cache={}
        )

        # 75 * 1.10 = 82.50 at position 50 -> 990 / 900 = 110.0 %.
        self.assertEqual(50.0, evaluation["bid_range_position"])
        self.assertAlmostEqual(110.0, evaluation["coverage_percent"])
        self.assertEqual("1.1000", evaluation["bidder_average_factor"])

    def test_buildCurrentFinancing_withAutoRenewed_usesDynamicAverage(self):
        bidding_round = BiddingRoundFactory.create(
            target_amount_per_year=Decimal("1000.00")
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("50.00"),
            min_amount=Decimal("40.00"),
            size=1,
        )
        ProductPriceFactory.create(product=product, size=1, price=Decimal("50.00"))
        ProductCapacityFactory.create(
            period=bidding_round.growing_period,
            product_type=bidding_round.product_type,
            capacity=4,
        )
        BidFactory.create(
            round=bidding_round,
            product=product,
            amount_1=Decimal("80.00"),
        )
        auto_renewed_subscription = SubscriptionFactory.create(
            member=MemberFactory.create(),
            product=product,
            period=bidding_round.growing_period,
            quantity=1,
            start_date=bidding_round.growing_period.start_date,
            end_date=bidding_round.growing_period.end_date,
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={auto_renewed_subscription},
        ):
            evaluation = BiddingRoundStatsService.build_public_evaluation(
                bidding_round, cache={}
            )

        # Bid 960 + auto share at the dynamic average (80) = 960 -> 1920 / 1000.
        self.assertAlmostEqual(192.0, evaluation["coverage_percent"])

    def test_autoRenewed_includedInCoverage(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("80.00"),
            min_amount=Decimal("60.00"),
        )
        BidFactory.create(
            round=bidding_round, product=product, amount_1=Decimal("80.00")
        )
        self._add_prices_for_bids(bidding_round)
        auto_renewed_subscription = SubscriptionFactory.create(
            member=MemberFactory.create(),
            product=product,
            period=bidding_round.growing_period,
            quantity=1,
            start_date=bidding_round.growing_period.start_date,
            end_date=bidding_round.growing_period.end_date,
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={auto_renewed_subscription},
        ):
            evaluation = BiddingRoundStatsService.build_admin_evaluation(
                bidding_round, cache={}
            )

        self.assertEqual("960.00", evaluation["auto_renewed_per_year"])
        self.assertEqual(1, len(evaluation["auto_renewed"]))
        self.assertEqual(192.0, evaluation["coverage_percent"])
        self.assertEqual("1.0000", evaluation["non_bidder_factor"])

    def test_buildPublicEvaluation_containsOnlyAggregates(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        member = MemberFactory.create()
        BidFactory.create(
            round=bidding_round,
            member=member,
            product=product,
            amount_1=Decimal("80.00"),
        )
        self._add_prices_for_bids(bidding_round)

        public = BiddingRoundStatsService.build_public_evaluation(
            bidding_round, cache={}
        )

        self.assertEqual(
            {
                "bidding_procedure",
                "bid_levels",
                "recommended_level",
                "bid_range_position",
                "coverage_status",
                "target_per_year",
                "capacity_shares",
                "current_shares",
                "utilization_percent",
                "coverage_percent",
                "bidder_average_per_month",
                "bidder_average_factor",
                "levels",
            },
            set(public),
        )
        self.assertNotIn(str(member), str(public))

    def test_includeAutoRenewedFalse_excludesAutoRenewedMembers(self):
        bidding_round = BiddingRoundFactory.create(include_auto_renewed=False)
        product = ProductFactory.create(type=bidding_round.product_type)
        BidFactory.create(
            round=bidding_round, product=product, amount_1=Decimal("80.00")
        )
        self._add_prices_for_bids(bidding_round)
        auto_renewed_subscription = SubscriptionFactory.create(
            member=MemberFactory.create(),
            product=product,
            period=bidding_round.growing_period,
            quantity=1,
            start_date=bidding_round.growing_period.start_date,
            end_date=bidding_round.growing_period.end_date,
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={auto_renewed_subscription},
        ):
            evaluation = BiddingRoundStatsService.build_admin_evaluation(
                bidding_round, cache={}
            )

        self.assertEqual("0", evaluation["auto_renewed_per_year"])
        self.assertEqual([], evaluation["auto_renewed"])

    def test_buildAdminEvaluation_missingLegalStatusParameter_raisesKeyError(self):
        bidding_round = BiddingRoundFactory.create(include_auto_renewed=False)
        TapirParameter.objects.filter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS
        ).delete()

        with self.assertRaises(KeyError):
            BiddingRoundStatsService.build_admin_evaluation(bidding_round, cache={})

    def test_buildExtraPositions_membership_appliesAssociationPrice(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        bidding_round = BiddingRoundFactory.create()
        membership_type = AssociationMembershipTypeFactory.create(
            order_in_bestell_wizard=-1
        )
        AssociationMembershipTypePriceFactory.create(
            type=membership_type,
            valid_from=bidding_round.growing_period.start_date,
            price=Decimal("5.00"),
        )
        BidFactory.create(round=bidding_round)

        positions = BiddingRoundStatsService.build_extra_positions(
            bidding_round, cache={}
        )

        self.assertTrue(positions["membership"]["applicable"])
        self.assertEqual(Decimal("60.00"), positions["membership"]["reached_per_year"])

    def test_buildExtraPositions_membershipFeeWaivedWithProducts_isNotApplicable(
        self,
    ):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(
            ParameterKeys.ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS, True
        )
        bidding_round = BiddingRoundFactory.create()
        membership_type = AssociationMembershipTypeFactory.create(
            order_in_bestell_wizard=-1
        )
        AssociationMembershipTypePriceFactory.create(
            type=membership_type,
            valid_from=bidding_round.growing_period.start_date,
            price=Decimal("5.00"),
        )
        BidFactory.create(round=bidding_round)
        self._add_prices_for_bids(bidding_round)

        positions = BiddingRoundStatsService.build_extra_positions(
            bidding_round, cache={}
        )
        projection = BiddingRoundStatsService.build_financing_projection(
            bidding_round, cache={}
        )

        self.assertFalse(positions["membership"]["applicable"])
        self.assertEqual(Decimal("0"), positions["membership"]["reached_per_year"])
        self.assertEqual(Decimal("0"), projection["membership_per_year"])

    def test_buildExtraPositions_deliveryCharge_sumsTheBids(self):
        bidding_round = BiddingRoundFactory.create()
        pickup_location = PickupLocationFactory.create()
        member = MemberFactory.create()
        MemberPickupLocationFactory.create(
            member=member,
            pickup_location=pickup_location,
            valid_from=bidding_round.growing_period.start_date
            - datetime.timedelta(days=1),
        )
        BidFactory.create(round=bidding_round, member=member)

        with patch.object(
            BiddingRoundDeliveryChargeService,
            "get_yearly_delivery_charge",
            return_value=Decimal("12.00"),
        ):
            positions = BiddingRoundStatsService.build_extra_positions(
                bidding_round, cache={}
            )

        self.assertTrue(positions["delivery_charge"]["applicable"])
        self.assertEqual(
            Decimal("12.00"), positions["delivery_charge"]["reached_per_year"]
        )

    def test_getNonBidderFactor_bidsBelowCatalogPrices_floorsTheFactorAtOne(self):
        bidding_round = BiddingRoundFactory.create(
            average_bid_locked_at=get_now(cache={}),
            locked_bidder_average_factor=Decimal("0.8750"),
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=1
        )
        BidFactory.create(
            round=bidding_round, product=product, amount_1=Decimal("70.00")
        )

        factor = BiddingRoundStatsService.get_non_bidder_factor(bidding_round, cache={})

        self.assertEqual(Decimal("1.0000"), factor)

    def test_getNonBidderFactor_afterLock_usesTheLockedFactor(self):
        bidding_round = BiddingRoundFactory.create()
        bidding_round.average_bid_locked_at = get_now(cache={})
        bidding_round.locked_bidder_average_factor = Decimal("1.0500")
        bidding_round.save()

        self.assertEqual(
            Decimal("1.0500"),
            BiddingRoundStatsService.get_non_bidder_factor(bidding_round, cache={}),
        )

    def test_getBidderAverageFactor_afterLock_usesTheLockedFactor(self):
        bidding_round = BiddingRoundFactory.create()
        bidding_round.average_bid_locked_at = get_now(cache={})
        bidding_round.locked_bidder_average_factor = Decimal("1.0500")
        bidding_round.save()

        self.assertEqual(
            Decimal("1.0500"),
            BiddingRoundStatsService.get_bidder_average_factor(bidding_round, cache={}),
        )

    def test_buildLockedAverageBid_surchargeOnBids_capsAtRed(self):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE, bid_levels=2
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=product, size=1
        )
        ProductPriceFactory.create(
            product=product,
            size=1,
            price=Decimal("100.00"),
            valid_from=bidding_round.growing_period.start_date,
        )
        BidFactory.create(
            round=bidding_round,
            product=product,
            amount_1=Decimal("70.00"),
            amount_2=Decimal("90.00"),
        )

        locked = BiddingRoundStatsService.build_locked_average_bid(
            bidding_round,
            position=0,
            surcharge_percent=50,
            surcharge_on_bids=True,
            surcharge_on_average=False,
            cache={},
        )

        self.assertEqual(Decimal("0.9000"), locked["factor"])

    def test_getAutoRenewedSubscriptions_withRenewingAndCreatedLinks_returnsOnlyNonBidders(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        renewing = self._create_subscription(
            member=MemberFactory.create(), product=product, round=bidding_round
        )
        created_non_bidder = self._create_subscription(
            member=MemberFactory.create(), product=product, round=bidding_round
        )
        BiddingRoundCreatedSubscription.objects.create(
            round=bidding_round,
            subscription=created_non_bidder,
            is_bidder_contract=False,
        )
        created_bidder = self._create_subscription(
            member=MemberFactory.create(), product=product, round=bidding_round
        )
        BiddingRoundCreatedSubscription.objects.create(
            round=bidding_round,
            subscription=created_bidder,
            is_bidder_contract=True,
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={renewing},
        ):
            subscriptions = BiddingRoundStatsService.get_auto_renewed_subscriptions(
                bidding_round, cache={}
            )

        subscription_ids = {subscription.id for subscription in subscriptions}
        self.assertIn(renewing.id, subscription_ids)
        self.assertIn(created_non_bidder.id, subscription_ids)
        self.assertNotIn(created_bidder.id, subscription_ids)

    def test_getAutoRenewedSubscriptions_unstartedPeriodWithExistingSubscription_includesIt(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        period = bidding_round.growing_period
        period.start_date = get_today(cache={}) + datetime.timedelta(days=30)
        period.end_date = period.start_date + datetime.timedelta(days=364)
        period.save()
        product = ProductFactory.create(type=bidding_round.product_type)
        existing = self._create_subscription(
            member=MemberFactory.create(), product=product, round=bidding_round
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value=set(),
        ):
            subscriptions = BiddingRoundStatsService.get_auto_renewed_subscriptions(
                bidding_round, cache={}
            )

        self.assertIn(existing.id, {subscription.id for subscription in subscriptions})

    def test_getAutoRenewedSubscriptions_startedPeriodWithExistingSubscription_excludesIt(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        period = bidding_round.growing_period
        period.start_date = get_today(cache={}) - datetime.timedelta(days=30)
        period.end_date = period.start_date + datetime.timedelta(days=364)
        period.save()
        existing = self._create_subscription(
            member=MemberFactory.create(),
            product=ProductFactory.create(type=bidding_round.product_type),
            round=bidding_round,
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value=set(),
        ):
            subscriptions = BiddingRoundStatsService.get_auto_renewed_subscriptions(
                bidding_round, cache={}
            )

        self.assertNotIn(
            existing.id, {subscription.id for subscription in subscriptions}
        )

    def test_getAutoRenewedByMember_withRenewingSubscription_returnsFullDetails(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        self._create_product_price(
            product, bidding_round, size=1, price=Decimal("90.00")
        )
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("90.00"),
        )
        pickup_location = PickupLocationFactory.create(name="Hof Nord")
        auto_member = MemberFactory.create(email="auto@example.com")
        MemberPickupLocationFactory.create(
            member=auto_member,
            pickup_location=pickup_location,
            valid_from=bidding_round.growing_period.start_date
            - datetime.timedelta(days=1),
        )
        renewing = self._create_subscription(
            member=auto_member,
            product=product,
            round=bidding_round,
            quantity=2,
        )
        bidder = MemberFactory.create()
        bidder_renewing = self._create_subscription(
            member=bidder, product=product, round=bidding_round
        )
        BidFactory.create(round=bidding_round, member=bidder, product=product)

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={renewing, bidder_renewing},
        ):
            result = BiddingRoundStatsService.get_auto_renewed_by_member(
                bidding_round, cache={}
            )

        self.assertNotIn(bidder.id, result)
        entry = result[auto_member.id]
        self.assertEqual("auto@example.com", entry["member_email"])
        self.assertEqual(pickup_location.id, entry["pickup_location_id"])
        self.assertEqual("Hof Nord", entry["pickup_location_name"])
        self.assertEqual(Decimal("2"), entry["shares"])
        self.assertEqual(Decimal("2160.00"), entry["euro_per_year"])
        self.assertEqual(Decimal("180"), entry["euro_per_month"])
        self.assertEqual(
            [
                {
                    "product_type_name": product.type.name,
                    "product_name": product.name,
                    "quantity": 2,
                }
            ],
            entry["items"],
        )
        self.assertEqual(entry["euro_per_month"], entry["monthly_reference"])
        self.assertEqual(entry["euro_per_year"], entry["yearly_reference"])

    def test_buildFinancingProjection_withBidAndCapacity_returnsSharesAndLevels(
        self,
    ):
        bidding_round = BiddingRoundFactory.create(
            target_amount_per_year=Decimal("1000.00")
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        self._create_product_price(product, bidding_round, size=1)
        ProductCapacityFactory.create(
            period=bidding_round.growing_period,
            product_type=bidding_round.product_type,
            capacity=10,
        )
        self._create_item_for(
            bidding_round=bidding_round,
            product=product,
            quantity=1,
            amount_1=Decimal("80.00"),
        )

        projection = BiddingRoundStatsService.build_financing_projection(
            bidding_round, cache={}
        )

        self.assertEqual(Decimal("1000.00"), projection["target_per_year"])
        self.assertEqual(Decimal("10.00"), projection["capacity_shares"])
        self.assertEqual(Decimal("1"), projection["bid_shares"])
        self.assertEqual(Decimal("9"), projection["remaining_shares"])
        self.assertEqual(Decimal("0"), projection["fixed_per_year"])
        self.assertEqual(
            Decimal("960.00"), projection["levels"]["green"]["reached_per_year"]
        )
        self.assertEqual(
            Decimal("80.00"),
            projection["levels"]["green"]["average_per_share_per_month"],
        )
        self.assertFalse(projection["membership_included_in_product_type"])

    def test_buildStatsAndTotals_withBid_returnsCoverageAndShares(self):
        bidding_round = BiddingRoundFactory.create(
            target_amount_per_year=Decimal("1000.00")
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        self._create_product_price(
            product, bidding_round, size=1, price=Decimal("80.00")
        )
        ProductCapacityFactory.create(
            period=bidding_round.growing_period,
            product_type=bidding_round.product_type,
            capacity=10,
        )
        self._create_item_for(
            bidding_round=bidding_round,
            product=product,
            quantity=1,
            amount_1=Decimal("80.00"),
        )

        stats = BiddingRoundStatsService.build_stats(bidding_round, cache={})

        self.assertEqual(1, len(stats))
        entry = stats[0]
        self.assertEqual(Decimal("1000.00"), entry["target_per_year"])
        self.assertEqual(Decimal("960.00"), entry["reached_per_year"])
        self.assertEqual(96.0, entry["percent"])
        self.assertEqual(Decimal("40.00"), entry["deficit"])
        self.assertEqual("yellow", entry["coverage_status"])
        self.assertEqual(Decimal("10.00"), entry["target_shares"])
        self.assertEqual(Decimal("1"), entry["reached_shares"])
        self.assertEqual(10.0, entry["shares_percent"])
        self.assertEqual(Decimal("9.00"), entry["shares_deficit"])
        self.assertEqual("red", entry["shares_coverage_status"])

        totals = BiddingRoundStatsService.build_totals(
            stats, extra_reached_per_year=Decimal("40.00")
        )

        self.assertEqual(Decimal("1000.00"), totals["reached_per_year"])
        self.assertEqual(100.0, totals["percent"])
        self.assertIsNone(totals["deficit"])
        self.assertEqual("green", totals["coverage_status"])

        average_bid = BiddingRoundStatsService.build_average_bid(
            bidding_round, cache={}
        )

        self.assertEqual(Decimal("1000.00"), average_bid["target_per_year"])
        self.assertEqual(Decimal("10.00"), average_bid["capacity_shares"])
        self.assertEqual(Decimal("1.0000"), average_bid["factor"])
        self.assertEqual(Decimal("80.00"), average_bid["amount_per_month"])

    def test_buildResultsTable_withBidAutoRenewedAndInactiveMember_marksEachMember(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        self._create_product_price(
            product, bidding_round, size=1, price=Decimal("80.00")
        )
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("80.00"),
        )
        pickup_location = PickupLocationFactory.create(name="Hof Süd")
        PickupLocationCapabilityFactory.create(
            pickup_location=pickup_location,
            product_type=bidding_round.product_type,
            max_capacity=10,
        )
        bid_member = MemberFactory.create()
        MemberPickupLocationFactory.create(
            member=bid_member,
            pickup_location=pickup_location,
            valid_from=bidding_round.growing_period.start_date
            - datetime.timedelta(days=1),
        )
        bid = BidFactory.create(
            round=bidding_round,
            member=bid_member,
            product=product,
            quantity=2,
            amount_1=Decimal("80.00"),
        )
        active_member = MemberFactory.create()
        self._create_subscription(
            member=active_member, product=product, round=bidding_round
        )
        auto_member = MemberFactory.create()
        auto_subscription = self._create_subscription(
            member=auto_member, product=product, round=bidding_round
        )
        inactive_member = MemberFactory.create()

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={auto_subscription},
        ):
            table = BiddingRoundStatsService.build_results_table(
                bidding_round, cache={}
            )

        members_by_id = {entry["member"].id: entry for entry in table["members"]}
        self.assertTrue(members_by_id[bid_member.id]["has_bid"])
        self.assertTrue(members_by_id[bid_member.id]["is_active_in_contract_period"])
        self.assertTrue(members_by_id[active_member.id]["is_active_in_contract_period"])
        self.assertFalse(members_by_id[inactive_member.id]["has_bid"])
        self.assertFalse(
            members_by_id[inactive_member.id]["is_active_in_contract_period"]
        )
        self.assertTrue(members_by_id[auto_member.id]["is_auto_renewed"])
        self.assertEqual(
            [
                {
                    "product_type_name": product.type.name,
                    "product_name": product.name,
                    "quantity": 1,
                }
            ],
            members_by_id[auto_member.id]["auto_renewed_items"],
        )
        self.assertEqual(
            Decimal("960.00"),
            members_by_id[auto_member.id]["auto_renewed_amount_per_year"],
        )
        self.assertEqual(
            Decimal("80.00"),
            members_by_id[auto_member.id]["auto_renewed_amount_per_month"],
        )

        pickup_entries = {
            entry["pickup_location"].id: entry for entry in table["pickup_locations"]
        }
        self.assertEqual(Decimal("10"), pickup_entries[pickup_location.id]["capacity"])
        self.assertEqual(Decimal("2"), pickup_entries[pickup_location.id]["demand"])
        self.assertEqual(20.0, pickup_entries[pickup_location.id]["fill_percent"])

    def test_buildAdminEvaluation_returnsAcceptanceFieldsAndEffectiveBidAmounts(
        self,
    ):
        bidding_round = BiddingRoundFactory.create(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE,
            bid_levels=2,
            target_amount_per_year=Decimal("1000.00"),
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        self._create_product_price(product, bidding_round, size=1)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("80.00"),
        )
        self._create_item_for(
            bidding_round=bidding_round,
            product=product,
            amount_1=Decimal("70.00"),
            amount_2=Decimal("90.00"),
        )
        auto_member = MemberFactory.create()
        auto_subscription = self._create_subscription(
            member=auto_member, product=product, round=bidding_round
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={auto_subscription},
        ):
            evaluation = BiddingRoundStatsService.build_admin_evaluation(
                bidding_round, cache={}, bid_range_position=100
            )

        self.assertTrue(
            {
                "display_name",
                "stats",
                "totals",
                "average_bid",
                "auto_renewed_enabled",
                "financing_projection",
                "results_table",
                "biddable_product",
                "pickup_locations",
                "bid_options",
                "contracts_created_at",
                "growing_period_id",
                "contracts",
            }.issubset(set(evaluation))
        )
        self.assertEqual(100.0, evaluation["bid_range_position"])
        self.assertEqual("90.00", evaluation["bids"][0]["effective_amount"])
        self.assertEqual("1080.00", evaluation["bids"][0]["amount_per_year"])
        self.assertIsNone(evaluation["bids"][0]["pickup_location_name"])
        auto_entry = evaluation["auto_renewed"][0]
        self.assertTrue(
            {
                "items",
                "pickup_location_id",
                "pickup_location_name",
                "shares",
                "euro_per_year",
                "euro_per_month",
                "member_email",
            }.issubset(set(auto_entry))
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={auto_subscription},
        ):
            evaluation_without_auto_renewed = (
                BiddingRoundStatsService.build_admin_evaluation(
                    bidding_round, cache={}, include_auto_renewed=False
                )
            )

        self.assertEqual([], evaluation_without_auto_renewed["auto_renewed"])
        self.assertEqual("0", evaluation_without_auto_renewed["auto_renewed_per_year"])

    def test_getAutoRenewedByMember_customPricedSubscription_usesKeptPrice(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        self._create_product_price(
            product, bidding_round, size=1, price=Decimal("90.00")
        )
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("90.00"),
        )
        member = MemberFactory.create()
        subscription = self._create_subscription(
            member=member, product=product, round=bidding_round, quantity=2
        )
        subscription.price_override = Decimal("25.00")
        subscription.save()

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={subscription},
        ):
            result = BiddingRoundStatsService.get_auto_renewed_by_member(
                bidding_round, cache={}
            )

        entry = result[member.id]
        self.assertEqual(Decimal("25.00"), entry["euro_per_month"])
        self.assertEqual(Decimal("300.00"), entry["euro_per_year"])
        self.assertEqual(entry["euro_per_month"], entry["monthly_reference"])
        self.assertEqual(entry["euro_per_year"], entry["yearly_reference"])

    def test_getAutoRenewedByMember_freeSubscription_countsZero(self):
        bidding_round = BiddingRoundFactory.create()
        product = ProductFactory.create(type=bidding_round.product_type)
        self._create_product_price(
            product, bidding_round, size=1, price=Decimal("90.00")
        )
        BiddingRoundProductPriceFactory.create(
            round=bidding_round,
            product=product,
            reference_value=Decimal("90.00"),
        )
        member = MemberFactory.create()
        subscription = self._create_subscription(
            member=member, product=product, round=bidding_round
        )
        subscription.price_override = Decimal("0")
        subscription.save()

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={subscription},
        ):
            result = BiddingRoundStatsService.get_auto_renewed_by_member(
                bidding_round, cache={}
            )

        entry = result[member.id]
        self.assertEqual(Decimal("0"), entry["euro_per_month"])
        self.assertEqual(Decimal("0"), entry["euro_per_year"])
        self.assertEqual(entry["euro_per_month"], entry["monthly_reference"])
        self.assertEqual(entry["euro_per_year"], entry["yearly_reference"])

    @staticmethod
    def _create_product_price(product, bidding_round, size=1, price=None):
        values = {
            "product": product,
            "size": size,
            "valid_from": bidding_round.growing_period.start_date
            - datetime.timedelta(days=1),
        }
        if price is not None:
            values["price"] = price
        ProductPriceFactory.create(**values)

    @staticmethod
    def _create_subscription(member, product, round, quantity=1):
        return SubscriptionFactory.create(
            member=member,
            product=product,
            period=round.growing_period,
            quantity=quantity,
            start_date=round.growing_period.start_date,
            end_date=round.growing_period.end_date,
        )

    @staticmethod
    def _create_item_for(bidding_round, product, bid=None, quantity=1, **amounts):
        return BidFactory.create(
            round=bidding_round,
            product=product,
            quantity=quantity,
            **amounts,
        )
