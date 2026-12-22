import datetime

from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from tapir.bidding_round.tests.factories import BiddingRoundFactory
from tapir.waiting_list.tests.factories import WaitingListEntryFactory
from tapir.wirgarten.models import OrderFeedback
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestOrderFeedbackListApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.admin = MemberFactory.create(is_superuser=True)
        self.client.force_login(self.admin)

    def _get(self, limit: int, source: str):
        return self.client.get(
            reverse("bestell_wizard:order_feedbacks"),
            {"limit": limit, "source": source},
        )

    def _create_wizard_and_bidding_round_feedback(self):
        OrderFeedback.objects.create(member=self.admin, feedback_text="Wizard")
        OrderFeedback.objects.create(
            member=self.admin,
            bidding_round=BiddingRoundFactory.create(),
            feedback_text="Bidding round",
        )

    def test_get_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self._get(limit=10, source="all")

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_moreFeedbacksThanTheLimit_returnsNewestFeedbacksAndTotalCount(self):
        now = timezone.now()
        for days_ago in [2, 0, 1]:
            feedback = OrderFeedback.objects.create(
                member=self.admin, feedback_text=f"{days_ago} days ago"
            )
            OrderFeedback.objects.filter(id=feedback.id).update(
                created_at=now - datetime.timedelta(days=days_ago)
            )

        response = self._get(limit=2, source="all")

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(3, response.json()["count"])
        self.assertEqual(
            ["0 days ago", "1 days ago"],
            [feedback["feedback_text"] for feedback in response.json()["results"]],
        )

    def test_get_feedbackFromMember_returnsContactDataAndLinkToMember(self):
        OrderFeedback.objects.create(member=self.admin, feedback_text="Text")

        response = self._get(limit=10, source="all")

        result = response.json()["results"][0]
        self.assertEqual(self.admin.first_name, result["first_name"])
        self.assertEqual(self.admin.last_name, result["last_name"])
        self.assertEqual(self.admin.email, result["email"])
        self.assertEqual(self.admin.get_absolute_url(), result["member_url"])

    def test_get_feedbackFromWaitingListEntry_returnsContactDataWithoutLink(self):
        entry = WaitingListEntryFactory.create(
            first_name="John", last_name="Doe", email="john@example.com"
        )
        OrderFeedback.objects.create(waiting_list_entry=entry, feedback_text="Text")

        response = self._get(limit=10, source="all")

        result = response.json()["results"][0]
        self.assertEqual("John", result["first_name"])
        self.assertEqual("Doe", result["last_name"])
        self.assertEqual("john@example.com", result["email"])
        self.assertIsNone(result["member_url"])

    def test_get_sourceIsAll_returnsFeedbacksFromBothSources(self):
        self._create_wizard_and_bidding_round_feedback()

        response = self._get(limit=10, source="all")

        self.assertEqual(2, response.json()["count"])

    def test_get_sourceIsBestellWizard_returnsOnlyFeedbackFromOrders(self):
        self._create_wizard_and_bidding_round_feedback()

        response = self._get(limit=10, source="bestell_wizard")

        self.assertEqual(
            ["Wizard"],
            [feedback["feedback_text"] for feedback in response.json()["results"]],
        )

    def test_get_sourceIsBiddingRound_returnsOnlyFeedbackFromBiddingRounds(self):
        self._create_wizard_and_bidding_round_feedback()

        response = self._get(limit=10, source="bidding_round")

        self.assertEqual(
            ["Bidding round"],
            [feedback["feedback_text"] for feedback in response.json()["results"]],
        )
