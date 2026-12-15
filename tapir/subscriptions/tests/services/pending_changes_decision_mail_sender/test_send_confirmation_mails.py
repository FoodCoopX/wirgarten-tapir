import datetime
from decimal import Decimal
from unittest.mock import patch, MagicMock

from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)
from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.subscriptions.services.pending_changes_decision_mail_sender import (
    PendingChangesDecisionMailSender,
)
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.models import Member
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    SubscriptionFactory,
    CoopShareTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(TransactionalTrigger, "fire_action", autospec=True)
class TestSendConfirmationMails(TapirUnitTest):
    def test_sendConfirmationMails_nothingGiven_sendsNoMail(
        self, mock_fire_action: MagicMock
    ):
        PendingChangesDecisionMailSender.send_confirmation_mails(
            subscriptions=[], share_transactions=[], solidarity_contributions=[]
        )

        mock_fire_action.assert_not_called()

    def test_sendConfirmationMails_severalMembers_sendsOneMailPerMemberWithTheirItems(
        self, mock_fire_action: MagicMock
    ):
        member_1 = self._build_member(member_id="member_1")
        member_2 = self._build_member(member_id="member_2")
        member_3 = self._build_member(member_id="member_3")
        subscriptions = [
            SubscriptionFactory.build(
                member=member_1, quantity=2, product__name="Product 1"
            ),
            SubscriptionFactory.build(
                member=member_2, quantity=7, product__name="Product 2"
            ),
        ]
        share_transactions = [
            CoopShareTransactionFactory.build(member=member_1, quantity=3),
            CoopShareTransactionFactory.build(member=member_1, quantity=2),
        ]
        solidarity_contributions = [
            SolidarityContributionFactory.build(
                member=member_3,
                amount=Decimal("20"),
                start_date=datetime.date(year=2027, month=1, day=1),
            ),
            SolidarityContributionFactory.build(
                member=member_3,
                amount=Decimal("12.50"),
                start_date=datetime.date(year=2026, month=6, day=1),
            ),
        ]

        PendingChangesDecisionMailSender.send_confirmation_mails(
            subscriptions=subscriptions,
            share_transactions=share_transactions,
            solidarity_contributions=solidarity_contributions,
        )

        self.assertEqual(3, mock_fire_action.call_count)
        trigger_data_by_member_id: dict[str, TransactionalTriggerData] = {
            call.kwargs["trigger_data"].recipient_id_in_base_queryset: call.kwargs[
                "trigger_data"
            ]
            for call in mock_fire_action.call_args_list
        }
        self.assertEqual(
            {member_1.id, member_2.id, member_3.id}, trigger_data_by_member_id.keys()
        )
        for trigger_data in trigger_data_by_member_id.values():
            self.assertEqual(Events.ORDER_CONFIRMED_BY_ADMIN, trigger_data.key)

        tokens_member_1 = trigger_data_by_member_id[member_1.id].token_data
        self.assertIn("2 × Product 1", tokens_member_1["contract_list"])
        self.assertNotIn("Product 2", tokens_member_1["contract_list"])
        self.assertEqual(5, tokens_member_1["number_of_coop_shares"])
        self.assertEqual("0,00", tokens_member_1["solidarity_contribution_amount"])
        self.assertEqual(
            "Kein Datum", tokens_member_1["solidarity_contribution_start_date"]
        )

        tokens_member_2 = trigger_data_by_member_id[member_2.id].token_data
        self.assertIn("7 × Product 2", tokens_member_2["contract_list"])
        self.assertEqual(0, tokens_member_2["number_of_coop_shares"])

        tokens_member_3 = trigger_data_by_member_id[member_3.id].token_data
        self.assertEqual(0, tokens_member_3["number_of_coop_shares"])
        self.assertEqual("12,50", tokens_member_3["solidarity_contribution_amount"])
        self.assertEqual(
            "01.06.2026", tokens_member_3["solidarity_contribution_start_date"]
        )

    @staticmethod
    def _build_member(member_id: str) -> Member:
        # member_id on related objects is read from Member's pk, the parent link.
        return MemberFactory.build(id=member_id, tapiruser_ptr_id=member_id)
