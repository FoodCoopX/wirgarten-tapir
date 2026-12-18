import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.bidding_round.services.bidding_round_config_service import (
    BiddingRoundConfigService,
)
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.services.round_config import RoundPriceInput
from tapir.bidding_round.tests.factories import BidFactory, BiddingRoundFactory
from tapir.bidding_round.tests.helpers import (
    add_round_price,
    build_config_changes,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    ProductFactory,
    ProductTypeFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestUpdateRoundConfig(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_updateRoundConfig_pricesReduced_keepsOnlyTheGivenProducts(self):
        growing_period = GrowingPeriodFactory.create()
        product_type = ProductTypeFactory.create()
        first_product = ProductFactory.create(type=product_type)
        second_product = ProductFactory.create(type=product_type)
        prices = [
            RoundPriceInput(
                product_id=product.id,
                reference_value=Decimal("90.00"),
                min_amount=Decimal("70.00"),
                size=Decimal("1"),
            )
            for product in (first_product, second_product)
        ]

        bidding_round = BiddingRoundService.create_round(
            growing_period=growing_period,
            name="Beitragsrunde Test",
            end_at=get_now(cache={}) + datetime.timedelta(days=30),
            product_type_id=product_type.id,
            prices=prices,
            update_existing_contracts=True,
            cache={},
        )
        BiddingRoundConfigService.update_round_config(
            bidding_round,
            build_config_changes(bidding_round, prices=[prices[0]]),
            cache={},
        )

        self.assertEqual(
            [first_product.id],
            list(bidding_round.prices.values_list("product_id", flat=True)),
        )

    def test_updateRoundConfig_givenBidsExistAndSensitiveChange_raisesValidationError(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        BidFactory.create(round=bidding_round)
        changes = build_config_changes(
            bidding_round, target_amount_per_year=Decimal("2000.00")
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Produktanteil und die Werte der Beitragsrunde können nur geändert werden, solange noch keine Gebote abgegeben wurden.",
        ):
            BiddingRoundConfigService.update_round_config(
                bidding_round, changes, cache={}
            )

    def test_updateRoundConfig_givenBidsExistAndUnchangedSensitiveValues_updatesName(
        self,
    ):
        bidding_round = BiddingRoundFactory.create()
        add_round_price(bidding_round)
        BidFactory.create(round=bidding_round)

        BiddingRoundConfigService.update_round_config(
            bidding_round,
            build_config_changes(bidding_round, name="Neuer Name"),
            cache={},
        )

        bidding_round.refresh_from_db()
        self.assertEqual("Neuer Name", bidding_round.name)

    def test_updateRoundConfig_targetAmountNegative_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create()

        with self.assertRaisesMessage(
            ValidationError, "Der Zielbetrag pro Jahr darf nicht negativ sein."
        ):
            BiddingRoundConfigService.update_round_config(
                bidding_round,
                build_config_changes(
                    bidding_round, target_amount_per_year=Decimal("-1")
                ),
                cache={},
            )

    def test_updateRoundConfig_startAfterEnd_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create()

        with self.assertRaisesMessage(
            ValidationError, "Das Startdatum darf nicht nach dem Enddatum liegen."
        ):
            BiddingRoundConfigService.update_round_config(
                bidding_round,
                build_config_changes(
                    bidding_round,
                    start_at=bidding_round.end_at + datetime.timedelta(days=1),
                ),
                cache={},
            )

    def test_updateRoundConfig_newProductType_removesTheOldPrices(self):
        bidding_round = BiddingRoundFactory.create()
        old_price = add_round_price(bidding_round)

        BiddingRoundConfigService.update_round_config(
            bidding_round,
            build_config_changes(
                bidding_round,
                product_type_id=ProductTypeFactory.create().id,
                prices=[],
            ),
            cache={},
        )

        self.assertFalse(bidding_round.prices.filter(pk=old_price.pk).exists())

    def test_updateRoundConfig_afterContractsWereCreated_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create(
            contracts_created_at=get_now(cache={})
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Die Beitragsrunde kann nach der Vertragserstellung nicht mehr geändert werden.",
        ):
            BiddingRoundConfigService.update_round_config(
                bidding_round,
                build_config_changes(bidding_round, name="Neuer Name"),
                cache={},
            )
