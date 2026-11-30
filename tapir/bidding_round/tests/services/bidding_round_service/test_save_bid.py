from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.bidding_round.models import Bid
from tapir.bidding_round.services.bid_input import BidConsents, BidInput
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.tests.helpers import create_active_round
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestSaveBid(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_saveBid_default_createsBidWithProductQuantityAndAmount(self):
        bidding_round, product = create_active_round()
        member = MemberFactory.create()

        BiddingRoundService.save_bid(
            member,
            bidding_round,
            BidInput(product_id=product.id, quantity=1, amount_1=Decimal("85.00")),
            cache={},
        )

        bid = Bid.objects.get(round=bidding_round, member=member)
        self.assertEqual(product, bid.product)
        self.assertEqual(1, bid.quantity)
        self.assertEqual(Decimal("85.00"), bid.amount_1)

    def test_saveBid_calledTwice_updatesTheSameBid(self):
        bidding_round, product = create_active_round()
        member = MemberFactory.create()

        BiddingRoundService.save_bid(
            member,
            bidding_round,
            BidInput(product_id=product.id, quantity=1, amount_1=Decimal("85.00")),
            cache={},
        )
        BiddingRoundService.save_bid(
            member,
            bidding_round,
            BidInput(product_id=product.id, quantity=3, amount_1=Decimal("95.00")),
            cache={},
        )

        self.assertEqual(1, Bid.objects.filter(round=bidding_round).count())
        bid = Bid.objects.get(round=bidding_round)
        self.assertEqual(3, bid.quantity)
        self.assertEqual(Decimal("95.00"), bid.amount_1)

    def test_saveBid_amountBelowMinimum_raisesValidationError(self):
        bidding_round, product = create_active_round()
        member = MemberFactory.create()

        with self.assertRaisesMessage(ValidationError, "Der Mindestbeitrag für"):
            BiddingRoundService.save_bid(
                member,
                bidding_round,
                BidInput(product_id=product.id, quantity=1, amount_1=Decimal("60.00")),
                cache={},
            )

    def test_saveBid_afterAverageLocked_raisesValidationError(self):
        bidding_round, product = create_active_round()
        member = MemberFactory.create()
        bidding_round.average_bid_locked_at = get_now(cache={})
        bidding_round.locked_bidder_average_per_share_per_month = Decimal("80.00")
        bidding_round.save()

        with self.assertRaisesMessage(
            ValidationError,
            "Gebote können nach dem Fixieren des Durchschnittsgebots nicht mehr geändert werden.",
        ):
            BiddingRoundService.save_bid(
                member,
                bidding_round,
                BidInput(
                    product_id=product.id,
                    quantity=1,
                    amount_1=Decimal("85.00"),
                ),
                cache={},
            )

    def test_saveBid_withEnforceConsentsAndMissingPrivacy_raisesValidationError(self):
        bidding_round, product = create_active_round()
        member = MemberFactory.create()

        with self.assertRaisesMessage(
            ValidationError, "Die Datenschutzerklärung muss akzeptiert sein."
        ):
            BiddingRoundService.save_bid(
                member,
                bidding_round,
                BidInput(
                    product_id=product.id,
                    quantity=1,
                    amount_1=Decimal("80.00"),
                ),
                cache={},
                consents=BidConsents(
                    enforce_consents=True,
                    privacy_policy_read=False,
                ),
            )
