import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from tapir.associations.models import (
    AssociationDepositPaymentOption,
    AssociationMembershipUpdatedLogEntry,
)
from tapir.associations.services.association_deposit_payment_creator import (
    AssociationDepositPaymentCreator,
)
from tapir.associations.services.association_deposit_signup_handler import (
    AssociationDepositSignupHandler,
)
from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestAssociationDepositSignupHandler(TapirIntegrationTest):
    @patch.object(
        AssociationDepositPaymentCreator, "create_deposit_and_payment", autospec=True
    )
    def test_createSignupDeposit_default_usesMembershipStartAndActor(
        self, mock_create_deposit_and_payment: MagicMock
    ):
        membership = AssociationMembershipFactory.build()
        actor = MemberFactory.build()
        cache = {}

        AssociationDepositSignupHandler.create_signup_deposit(
            membership=membership,
            amount=Decimal("250"),
            payment_option=AssociationDepositPaymentOption.ONCE,
            actor=actor,
            cache=cache,
        )

        mock_create_deposit_and_payment.assert_called_once_with(
            member=membership.member,
            amount=Decimal("250"),
            start_date=membership.start_date,
            actor=actor,
            cache=cache,
        )

    @patch.object(
        AssociationDepositPaymentCreator, "create_deposit_and_payment", autospec=True
    )
    def test_createSignupDeposit_individualAgreement_recordsAttributedRequestOnly(
        self, mock_create_deposit_and_payment: MagicMock
    ):
        now = mock_timezone(test=self, now=datetime.datetime(2026, 11, 5, 12))
        membership = AssociationMembershipFactory.create()
        actor = MemberFactory.create(is_superuser=True)

        AssociationDepositSignupHandler.create_signup_deposit(
            membership=membership,
            amount=Decimal("0"),
            payment_option=AssociationDepositPaymentOption.INDIVIDUAL_AGREEMENT,
            actor=actor,
            cache={},
        )

        membership.refresh_from_db()
        self.assertEqual(now, membership.deposit_agreement_requested_at)
        entry = AssociationMembershipUpdatedLogEntry.objects.get()
        self.assertEqual(membership.member_id, entry.user_id)
        self.assertEqual(actor.pk, entry.actor_id)
        mock_create_deposit_and_payment.assert_not_called()
