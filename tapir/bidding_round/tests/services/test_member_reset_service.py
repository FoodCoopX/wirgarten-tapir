import datetime
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError

from tapir.bidding_round.config import BIDDING_ROUND_STATUS_CLOSED
from tapir.bidding_round.models import (
    BiddingRoundCreatedSubscription,
    BiddingRoundMemberResetLogEntry,
    BiddingRoundMemberSoliChange,
)
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.services.bidding_round_standard_price_service import (
    BiddingRoundStandardPriceService,
)
from tapir.bidding_round.services.contract_creator import ContractCreator
from tapir.bidding_round.services.member_reset_service import MemberResetService
from tapir.bidding_round.tests.factories import (
    BidFactory,
    BiddingRoundFactory,
    BiddingRoundProductPriceFactory,
)
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.subscriptions.services.automatic_subscription_renewal_service import (
    AutomaticSubscriptionRenewalService,
)
from tapir.wirgarten.models import MandateReference, Subscription
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MandateReferenceFactory,
    MemberFactory,
    ProductFactory,
    ProductPriceFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestMemberReset(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def _closed_round_with_bid(self, quantity=1, other_bids=None):
        period = GrowingPeriodFactory.create(
            start_date=get_now(cache={}).date() + datetime.timedelta(days=30)
        )
        bidding_round = BiddingRoundFactory.create(
            growing_period=period, status=BIDDING_ROUND_STATUS_CLOSED
        )
        product = ProductFactory.create(type=bidding_round.product_type)
        ProductPriceFactory.create(
            product=product,
            price=Decimal("50.00"),
            size=1,
            valid_from=period.start_date - datetime.timedelta(days=1),
        )
        BiddingRoundProductPriceFactory.create(round=bidding_round, product=product)
        bid = BidFactory.create(
            round=bidding_round,
            product=product,
            quantity=quantity,
            amount_1=Decimal("80.00"),
        )
        for other_quantity, other_amount in other_bids or []:
            other_bid = BidFactory.create(
                round=bidding_round,
                product=product,
                quantity=other_quantity,
                amount_1=other_amount,
            )
            other_bid.admin_confirmed = get_now(cache={})
            other_bid.save()
        BiddingRoundService.lock_average_bid(
            bidding_round,
            position=0,
            surcharge_percent=0,
            surcharge_on_bids=False,
            surcharge_on_average=False,
            cache={},
        )
        BiddingRoundStandardPriceService.align_standard_prices(bidding_round, cache={})
        bid.admin_confirmed = get_now(cache={})
        bid.save()
        return bidding_round, bid, product, period

    def _create_contracts(self, bidding_round, actor):
        return ContractCreator.create_contracts_from_bids(
            bidding_round,
            cache={},
            bid_ids=None,
            create_auto_renewed_contracts=False,
            actor=actor,
        )

    def test_resetMembers_withoutReason_raisesValidationError(self):
        bidding_round, bid, _product, _period = self._closed_round_with_bid()
        self._create_contracts(bidding_round, bid.member)

        with self.assertRaises(ValidationError):
            MemberResetService.reset_members(
                bidding_round, actor=bid.member, reason="   ", cache={}
            )

    def test_resetMembers_withCreatedContracts_deletesSubscriptionsAndRevertsContribution(
        self,
    ):
        bidding_round, bid, product, period = self._closed_round_with_bid(
            other_bids=[(1, Decimal("50.00"))]
        )
        result = self._create_contracts(bidding_round, bid.member)
        self.assertEqual([], result.errors)
        subscription = Subscription.objects.get(member=bid.member, product=product)
        contribution = SolidarityContribution.objects.get(
            member=bid.member, start_date=period.start_date
        )

        results = MemberResetService.reset_members(
            bidding_round,
            actor=bid.member,
            reason="Neue Verteilung",
            cache={},
        )

        self.assertEqual("resetted", results[0]["state"])
        self.assertEqual(1, results[0]["subscriptions_deleted"])
        self.assertTrue(results[0]["contribution_reverted"])
        self.assertFalse(Subscription.objects.filter(pk=subscription.pk).exists())
        self.assertFalse(
            SolidarityContribution.objects.filter(pk=contribution.pk).exists()
        )
        self.assertFalse(
            BiddingRoundCreatedSubscription.objects.filter(round=bidding_round).exists()
        )
        self.assertFalse(
            BiddingRoundMemberSoliChange.objects.filter(round=bidding_round).exists()
        )
        bidding_round.refresh_from_db()
        self.assertIsNone(bidding_round.contracts_created_at)

    def test_resetMembers_restoresThePreviousContribution(self):
        bidding_round, bid, product, period = self._closed_round_with_bid()
        non_bidder = MemberFactory.create()
        previous = SolidarityContribution.objects.create(
            member=non_bidder,
            amount=Decimal("10.00"),
            start_date=period.start_date - datetime.timedelta(days=100),
            end_date=period.end_date,
        )
        current = SubscriptionFactory.create(
            member=non_bidder,
            product=product,
            period=period,
            quantity=1,
            start_date=period.start_date,
            end_date=period.end_date,
            price_override=Decimal("50.00"),
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={current},
        ):
            self._create_contracts(bidding_round, bid.member)

        soli_change = BiddingRoundMemberSoliChange.objects.get(
            round=bidding_round, member=non_bidder
        )
        self.assertEqual(previous, soli_change.previous_contribution)
        previous.refresh_from_db()
        self.assertIsNotNone(previous.cancellation_ts)

        results = MemberResetService.reset_members(
            bidding_round,
            actor=bid.member,
            reason="Neue Verteilung",
            cache={},
        )
        member_results = {result["member_id"]: result for result in results}
        self.assertTrue(member_results[non_bidder.id]["contribution_reverted"])

        previous.refresh_from_db()
        self.assertIsNone(previous.cancellation_ts)
        self.assertEqual(period.end_date, previous.end_date)
        self.assertEqual(Decimal("10.00"), previous.amount)
        self.assertFalse(
            BiddingRoundMemberSoliChange.objects.filter(round=bidding_round).exists()
        )

    def test_resetMembers_withMemberIds_resetsOnlyTheSelection(self):
        bidding_round, bid, product, _period = self._closed_round_with_bid()
        other_bid = BidFactory.create(
            round=bidding_round,
            product=product,
            amount_1=Decimal("90.00"),
        )
        other_bid.admin_confirmed = get_now(cache={})
        other_bid.save()
        self._create_contracts(bidding_round, bid.member)

        results = MemberResetService.reset_members(
            bidding_round,
            actor=bid.member,
            reason="Neue Verteilung",
            cache={},
            member_ids=[bid.member_id, other_bid.member_id, "does-not-exist"],
        )

        self.assertEqual("resetted", results[0]["state"])
        self.assertEqual("resetted", results[1]["state"])
        self.assertEqual(2, len(results))
        self.assertFalse(
            Subscription.objects.filter(member=bid.member, product=product).exists()
        )
        self.assertFalse(
            Subscription.objects.filter(
                member=other_bid.member, product=product
            ).exists()
        )
        bidding_round.refresh_from_db()
        self.assertIsNone(bidding_round.contracts_created_at)

    def test_resetMembers_withUntouchedMember_returnsSkippedWithoutLog(self):
        bidding_round, bid, _product, _period = self._closed_round_with_bid()
        untouched = MemberFactory.create()

        results = MemberResetService.reset_members(
            bidding_round,
            actor=bid.member,
            reason="Neue Verteilung",
            cache={},
            member_ids=[untouched.id],
        )

        self.assertEqual("skipped", results[0]["state"])
        self.assertEqual(0, results[0]["subscriptions_deleted"])
        self.assertFalse(results[0]["contribution_reverted"])
        self.assertFalse(
            BiddingRoundMemberResetLogEntry.objects.filter(user=untouched).exists()
        )

    def test_resetMembers_withoutHandledMembers_returnsNoResults(self):
        bidding_round, bid, _product, _period = self._closed_round_with_bid()

        results = MemberResetService.reset_members(
            bidding_round,
            actor=bid.member,
            reason="Neue Verteilung",
            cache={},
        )

        self.assertEqual([], results)

    def test_resetMembers_afterFullReset_canRecreateContracts(self):
        bidding_round, bid, product, _period = self._closed_round_with_bid()
        self._create_contracts(bidding_round, bid.member)
        MemberResetService.reset_members(
            bidding_round,
            actor=bid.member,
            reason="Neue Verteilung",
            cache={},
        )

        result = ContractCreator.create_contracts_from_bids(
            bidding_round,
            cache={},
            bid_ids=[bid.id],
            create_auto_renewed_contracts=False,
            actor=bid.member,
        )

        self.assertEqual([], result.errors)
        self.assertEqual(1, len(result.subscriptions))
        self.assertTrue(
            Subscription.objects.filter(member=bid.member, product=product).exists()
        )

    def test_resetMembers_writesLogEntryForEachResettedMember(self):
        bidding_round, bid, _product, _period = self._closed_round_with_bid(
            other_bids=[(1, Decimal("50.00"))]
        )
        admin = MemberFactory.create()
        self._create_contracts(bidding_round, admin)

        MemberResetService.reset_members(
            bidding_round,
            actor=admin,
            reason="Neue Verteilung",
            cache={},
        )

        log_entry = BiddingRoundMemberResetLogEntry.objects.get(user=bid.member)
        self.assertEqual(bidding_round.name, log_entry.round_name)
        self.assertEqual(admin.id, log_entry.actor_id)
        self.assertEqual(1, log_entry.subscriptions_deleted)
        self.assertTrue(log_entry.contribution_reverted)
        self.assertEqual("Neue Verteilung", log_entry.reason)

    def test_resetMembers_deletesOrphanedMandateReferences(self):
        bidding_round, bid, _product, _period = self._closed_round_with_bid()
        self._create_contracts(bidding_round, bid.member)
        self.assertTrue(MandateReference.objects.filter(member=bid.member).exists())

        MemberResetService.reset_members(
            bidding_round,
            actor=bid.member,
            reason="Neue Verteilung",
            cache={},
        )

        self.assertFalse(MandateReference.objects.filter(member=bid.member).exists())

    def test_memberHandled_tracksTheRoundState(self):
        bidding_round, bid, _product, _period = self._closed_round_with_bid()
        self.assertFalse(MemberResetService.member_handled(bidding_round, bid.member))
        self.assertFalse(MemberResetService.round_has_applied_state(bidding_round))

        self._create_contracts(bidding_round, bid.member)
        self.assertTrue(MemberResetService.member_handled(bidding_round, bid.member))
        self.assertTrue(MemberResetService.round_has_applied_state(bidding_round))
        self.assertEqual(
            {bid.member_id}, MemberResetService.handled_member_ids(bidding_round)
        )

        MemberResetService.reset_members(
            bidding_round,
            actor=bid.member,
            reason="Neue Verteilung",
            cache={},
        )
        self.assertFalse(MemberResetService.member_handled(bidding_round, bid.member))
        self.assertFalse(MemberResetService.round_has_applied_state(bidding_round))
        self.assertEqual(set(), MemberResetService.handled_member_ids(bidding_round))

    def test_resetMembers_keepsPreExistingContributionOfNonBidder(self):
        bidding_round, bid, product, period = self._closed_round_with_bid()
        non_bidder = MemberFactory.create()
        existing = SolidarityContribution.objects.create(
            member=non_bidder,
            amount=Decimal("200.00"),
            start_date=period.start_date,
            end_date=period.end_date,
        )
        current = SubscriptionFactory.create(
            member=non_bidder,
            product=product,
            period=period,
            quantity=1,
            start_date=period.start_date,
            end_date=period.end_date,
            price_override=Decimal("50.00"),
        )

        with patch.object(
            AutomaticSubscriptionRenewalService,
            "get_subscriptions_that_will_be_renewed",
            return_value={current},
        ):
            self._create_contracts(bidding_round, bid.member)

        self.assertFalse(
            BiddingRoundMemberSoliChange.objects.filter(
                round=bidding_round, member=non_bidder
            ).exists()
        )

        MemberResetService.reset_members(
            bidding_round,
            actor=bid.member,
            reason="Neue Verteilung",
            cache={},
        )

        existing.refresh_from_db()
        self.assertEqual(Decimal("200.00"), existing.amount)
        self.assertEqual(period.end_date, existing.end_date)
