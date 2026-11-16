from decimal import Decimal

from tapir.bidding_round.config import (
    BIDDING_ROUND_PROCEDURE_BID_RANGE,
    BIDDING_ROUND_PROCEDURE_SIMPLE,
)
from tapir.bidding_round.services.bidding_round_stats_service import (
    BiddingRoundStatsService,
)
from tapir.bidding_round.tests.factories import (
    BidFactory,
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.wirgarten.tests.factories import (
    ProductCapacityFactory,
    ProductFactory,
    ProductPriceFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestBiddingRoundStatsService(TapirIntegrationTest):
    def test_buildAdminEvaluation_default_sumsAmountsAndComputesCoverage(self):
        bidding_round = BiddingRoundFactory.create(
            target_amount_per_year=Decimal("1000.00")
        )
        for amount in (Decimal("50.00"), Decimal("100.00")):
            BidFactory.create(round=bidding_round, amount_1=amount)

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
            0.0, BiddingRoundStatsService.get_coverage_percent(bidding_round)
        )

    def test_getBidderAveragePerMonth_withoutBids_returnsZero(self):
        bidding_round = BiddingRoundFactory.create()

        self.assertEqual(
            Decimal("0"),
            BiddingRoundStatsService.get_bidder_average_per_month(bidding_round),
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
            2, BiddingRoundStatsService.get_recommended_level(bidding_round)
        )
        self.assertEqual(
            Decimal("50"), BiddingRoundStatsService.get_default_position(bidding_round)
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
            2, BiddingRoundStatsService.get_recommended_level(bidding_round)
        )
        self.assertEqual(
            Decimal("50"), BiddingRoundStatsService.get_default_position(bidding_round)
        )

    def test_recommendedLevel_simpleWithThreeLevels_returnsThirdLevel(self):
        bidding_round = self._create_three_level_round(
            (Decimal("60.00"), Decimal("70.00"), Decimal("80.00"))
        )

        self.assertEqual(
            3, BiddingRoundStatsService.get_recommended_level(bidding_round)
        )
        self.assertEqual(
            Decimal("100"), BiddingRoundStatsService.get_default_position(bidding_round)
        )

    def test_recommendedLevel_simpleWithThreeLevels_returnsFirstLevel(self):
        bidding_round = self._create_three_level_round(
            (Decimal("100.00"), Decimal("110.00"), Decimal("120.00"))
        )

        self.assertEqual(
            1, BiddingRoundStatsService.get_recommended_level(bidding_round)
        )
        self.assertEqual(
            Decimal("0"), BiddingRoundStatsService.get_default_position(bidding_round)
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

        levels = BiddingRoundStatsService.build_levels_evaluation(bidding_round)

        self.assertEqual({"green", "red"}, set(levels))
        self.assertEqual("red", levels["green"]["coverage_status"])
        self.assertEqual("green", levels["red"]["coverage_status"])

    def test_buildLevelsEvaluation_simpleWithThreeLevels_usesLevelPositions(self):
        bidding_round = self._create_three_level_round(
            (Decimal("60.00"), Decimal("90.00"), Decimal("120.00"))
        )

        levels = BiddingRoundStatsService.build_levels_evaluation(bidding_round)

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

    def test_buildPublicEvaluation_severalShareSizes_usesShareWeightedAverage(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        small_product = ProductFactory.create(type=bidding_round.product_type)
        large_product = ProductFactory.create(type=bidding_round.product_type)
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=small_product, size=1
        )
        BiddingRoundProductPriceFactory.create(
            round=bidding_round, product=large_product, size=2
        )
        ProductPriceFactory.create(product=small_product, size=1)
        ProductPriceFactory.create(product=large_product, size=2)
        BidFactory.create(
            round=bidding_round,
            product=small_product,
            amount_1=Decimal("100.00"),
        )
        BidFactory.create(
            round=bidding_round,
            product=large_product,
            amount_1=Decimal("50.00"),
        )

        evaluation = BiddingRoundStatsService.build_public_evaluation(
            bidding_round, cache={}
        )

        self.assertEqual("75.00", evaluation["bidder_average_per_month"])
        self.assertEqual("50.00", evaluation["bidder_average_per_share_per_month"])
