from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.accounts.models import TapirUser
from tapir.bidding_round.config import BIDDING_ROUND_PROCEDURE_BID_RANGE
from tapir.bidding_round.tests.helpers import (
    bid_payload,
    bid_range_payload,
    create_open_round,
    get_product_for_round,
)
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.wirgarten.models import OrderFeedback
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory, SubscriptionFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(BIDDING_ROUND_FEATURE_ENABLED=True)
class TestMemberBidView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)

    def test_get_loggedInWithoutMember_returns403(self):
        bidding_round = create_open_round()
        self.client.force_login(
            TapirUser.objects.create(
                username="staff",
                first_name="Staff",
                last_name="Account",
                email="staff@example.com",
            )
        )

        response = self.client.get(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_anonymous_returns401(self):
        bidding_round = create_open_round()

        response = self.client.get(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_401_UNAUTHORIZED)

    def test_post_validBid_storesBid(self):
        bidding_round = create_open_round()
        self.client.force_login(MemberFactory.create())

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=bid_payload(bidding_round, quantity=2),
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        get_response = self.client.get(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id])
        )
        self.assertStatusCode(get_response, status.HTTP_200_OK)
        bid = get_response.data["bid"]
        self.assertEqual("80.00", bid["amount_1"])
        self.assertEqual(2, bid["quantity"])
        self.assertEqual("1920.00", bid["amount_per_year"])
        self.assertEqual("1920.00", bid["total_per_year"])
        self.assertEqual(get_product_for_round(bidding_round).id, bid["product_id"])

    def test_post_bidRangeBid_storesTwoAmounts(self):
        bidding_round = create_open_round(
            bidding_procedure=BIDDING_ROUND_PROCEDURE_BID_RANGE, bid_levels=2
        )
        self.client.force_login(MemberFactory.create())

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=bid_range_payload(bidding_round, quantity=2),
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        bid = self.client.get(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id])
        ).data["bid"]
        self.assertEqual("70.00", bid["amount_1"])
        self.assertEqual("90.00", bid["amount_2"])
        self.assertIsNone(bid["amount_3"])
        self.assertEqual(2, bid["quantity"])

    def test_post_quantityOutOfRange_returns400(self):
        bidding_round = create_open_round()
        self.client.force_login(MemberFactory.create())

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=bid_payload(bidding_round, quantity=6),
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)

    def test_get_withExistingSubscription_returnsCurrentQuantity(self):
        bidding_round = create_open_round()
        member = MemberFactory.create()
        self.client.force_login(member)
        SubscriptionFactory.create(
            member=member,
            product=get_product_for_round(bidding_round),
            period=bidding_round.growing_period,
            quantity=2,
            start_date=bidding_round.growing_period.start_date,
            end_date=bidding_round.growing_period.end_date,
        )

        response = self.client.get(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(
            2,
            response.data["biddable_product"]["products"][0]["current_quantity"],
        )

    def test_post_amountBelowMinimum_returns400(self):
        bidding_round = create_open_round()
        self.client.force_login(MemberFactory.create())

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=bid_payload(bidding_round, amount="10.00"),
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)

    def test_post_withoutAmount_returns400(self):
        bidding_round = create_open_round()
        self.client.force_login(MemberFactory.create())

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data={
                "product_id": get_product_for_round(bidding_round).id,
                "quantity": 1,
            },
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)

    def test_post_withSepaAndPrivacyData_updatesMemberAndSetsConsents(self):
        bidding_round = create_open_round()
        member = MemberFactory.create(
            account_owner=None,
            iban=None,
            sepa_consent=None,
            withdrawal_consent=None,
            privacy_consent=None,
        )
        self.client.force_login(member)
        payload = bid_payload(bidding_round, amount="80.00")
        payload.update(
            {
                "sepa_allowed": True,
                "account_owner": "Neue Inhaberin",
                "iban": "DE89370400440532013000",
                "payment_rhythm": "monthly",
                "privacy_policy_read": True,
                "cancellation_policy_read": True,
                "contract_accepted": True,
            }
        )

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        member.refresh_from_db()
        self.assertEqual("Neue Inhaberin", member.account_owner)
        self.assertEqual("DE89370400440532013000", member.iban)
        self.assertIsNotNone(member.sepa_consent)
        self.assertIsNotNone(member.withdrawal_consent)
        self.assertIsNotNone(member.privacy_consent)
        self.assertEqual(
            "monthly",
            MemberPaymentRhythmService.get_member_payment_rhythm(
                member=member,
                reference_date=bidding_round.growing_period.start_date,
                cache={},
            ),
        )

    def test_post_withoutPrivacyConsent_returns400(self):
        bidding_round = create_open_round()
        self.client.force_login(MemberFactory.create())
        payload = bid_payload(bidding_round, amount="80.00")
        payload["privacy_policy_read"] = False

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            "Die Datenschutzerklärung muss akzeptiert sein.", response.data["error"]
        )

    def test_post_withoutCancellationPolicyRead_returns400(self):
        bidding_round = create_open_round()
        self.client.force_login(MemberFactory.create())
        payload = bid_payload(bidding_round, amount="80.00")
        payload["cancellation_policy_read"] = False

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            "Die Widerrufsbelehrung muss akzeptiert sein.", response.data["error"]
        )

    def test_post_withoutContractAccepted_returns400(self):
        bidding_round = create_open_round()
        self.client.force_login(MemberFactory.create())
        payload = bid_payload(bidding_round, amount="80.00")
        payload["contract_accepted"] = False

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            "Vertragsgrundsätze müssen akzeptiert sein.", response.data["error"]
        )

    def test_post_withSepaAllowedButWithoutIban_returns400(self):
        bidding_round = create_open_round()
        self.client.force_login(MemberFactory.create(iban=None))
        payload = bid_payload(bidding_round, amount="80.00")
        payload["sepa_allowed"] = True
        payload["iban"] = ""

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            "Für die SEPA-Zustimmung wird eine IBAN benötigt.", response.data["error"]
        )

    def test_post_withFeedback_createsOrderFeedback(self):
        bidding_round = create_open_round()
        member = MemberFactory.create()
        self.client.force_login(member)
        payload = bid_payload(bidding_round, amount="80.00")
        payload["feedback"] = "Tolles Angebot!"

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        feedback_entries = OrderFeedback.objects.filter(member=member)
        self.assertEqual(1, feedback_entries.count())
        self.assertEqual("Tolles Angebot!", feedback_entries.first().feedback_text)

    def test_post_withFeedbackTwice_updatesTheSameFeedback(self):
        bidding_round = create_open_round()
        member = MemberFactory.create()
        self.client.force_login(member)
        payload = bid_payload(bidding_round, amount="80.00")

        for feedback in ("Erstes Feedback", "Zweites Feedback"):
            payload["feedback"] = feedback
            response = self.client.post(
                reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
                data=payload,
                content_type="application/json",
            )
            self.assertStatusCode(response, status.HTTP_200_OK)

        feedback_entries = OrderFeedback.objects.filter(
            member=member, bidding_round=bidding_round
        )
        self.assertEqual(1, feedback_entries.count())
        self.assertEqual("Zweites Feedback", feedback_entries.get().feedback_text)

    def test_post_withoutFeedback_createsNoOrderFeedback(self):
        bidding_round = create_open_round()
        member = MemberFactory.create()
        self.client.force_login(member)
        payload = bid_payload(bidding_round, amount="80.00")
        payload["feedback"] = ""

        response = self.client.post(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id]),
            data=payload,
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertFalse(OrderFeedback.objects.filter(member=member).exists())
