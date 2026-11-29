import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError

from tapir.associations.models import (
    AssociationDepositAgreedLogEntry,
    AssociationMembership,
    AssociationMembershipUpdatedLogEntry,
)
from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.associations.services.association_deposit_payment_creator import (
    AssociationDepositPaymentCreator,
)
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.payments.config import PAYMENT_TYPE_ASSOCIATION_DEPOSIT
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestAssociationDepositPaymentCreator(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self._set_parameter(key=ParameterKeys.PAYMENT_DUE_DAY, value=5)
        self.member = MemberFactory.create(
            sepa_consent=datetime.datetime(2020, 1, 1, tzinfo=datetime.UTC)
        )

    def test_createDepositAndPayment_default_linksScheduledPaymentToMemberDeposit(self):
        payment = AssociationDepositPaymentCreator.create_deposit_and_payment(
            member=self.member,
            amount=Decimal("200"),
            start_date=datetime.date(2027, 1, 6),
            actor=self.member,
            cache={},
        )
        self.assertEqual(payment.association_deposit_transaction.member, self.member)
        self.assertEqual(Decimal("200"), payment.association_deposit_transaction.amount)
        self.assertEqual(
            datetime.date(2027, 1, 6), payment.association_deposit_transaction.valid_at
        )
        log = AssociationDepositAgreedLogEntry.objects.get()
        self.assertEqual(self.member.pk, log.actor_id)
        self.assertEqual(self.member.pk, log.user_id)
        self.assertEqual(payment.type, PAYMENT_TYPE_ASSOCIATION_DEPOSIT)
        self.assertEqual(payment.due_date, datetime.date(2027, 2, 5))

    def test_validatePayment_missingConsent_raisesError(self):
        self.member.sepa_consent = None
        with self.assertRaisesMessage(ValidationError, "gültige SEPA-Zustimmung"):
            AssociationDepositPaymentCreator.validate_payment(
                member=self.member, amount=Decimal("200"), cache={}
            )

    def test_createDepositAndPayment_pendingRequests_clearsOnlyMembersRequests(self):
        requested_at = datetime.datetime(2026, 11, 5, tzinfo=datetime.UTC)
        for year in (2025, 2026):
            AssociationMembershipFactory.create(
                member=self.member,
                start_date=datetime.date(year, 1, 1),
                end_date=datetime.date(year, 12, 31),
                deposit_agreement_requested_at=requested_at,
            )
        other = AssociationMembershipFactory.create(
            deposit_agreement_requested_at=requested_at
        )
        actor = MemberFactory.create(is_superuser=True)

        AssociationDepositPaymentCreator.create_deposit_and_payment(
            member=self.member,
            amount=Decimal("200"),
            start_date=datetime.date(2027, 1, 6),
            actor=actor,
            cache={},
        )

        self.assertEqual(
            [None, None],
            list(
                AssociationMembership.objects.filter(member=self.member).values_list(
                    "deposit_agreement_requested_at", flat=True
                )
            ),
        )
        other.refresh_from_db()
        self.assertEqual(requested_at, other.deposit_agreement_requested_at)
        self.assertCountEqual(
            [(self.member.pk, actor.pk)] * 2,
            AssociationMembershipUpdatedLogEntry.objects.values_list(
                "user_id", "actor_id"
            ),
        )
