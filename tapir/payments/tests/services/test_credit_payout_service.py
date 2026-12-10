import datetime
from decimal import Decimal

from django.utils import timezone

from tapir.payments.services.credit_payout_service import CreditPayoutService
from tapir.payments.tests.factories import MemberCreditFactory
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestCreditPayoutService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_createPayout_createsOneNegativePaymentAndFinalizesTheCredit(self):
        member = MemberFactory.create()
        credit = MemberCreditFactory.create(
            member=member,
            amount=Decimal("10.00"),
            due_date=datetime.date(year=2026, month=1, day=31),
        )

        payout = CreditPayoutService.create_payout(credit=credit, cache={})

        self.assertIsNotNone(payout)
        self.assertEqual(Decimal("-10.00"), payout.amount)
        self.assertEqual("Auszahlung", payout.type)
        self.assertEqual(credit.due_date, payout.due_date)
        self.assertEqual(member.id, payout.mandate_ref.member_id)

        credit.refresh_from_db()
        self.assertEqual(payout.id, credit.payout_payment_id)
        self.assertIsNotNone(credit.settled_on)

        same_payout = CreditPayoutService.create_payout(credit=credit, cache={})
        self.assertEqual(payout.id, same_payout.id)
        self.assertEqual(1, Payment.objects.count())

    def test_createPayout_settledBeforeThePayoutFeature_createsNoPayout(self):
        credit = MemberCreditFactory.create(
            amount=Decimal("10.00"),
            due_date=datetime.date(year=2026, month=1, day=31),
            settled_on=timezone.now(),
        )

        payout = CreditPayoutService.create_payout(credit=credit, cache={})

        self.assertIsNone(payout)
        self.assertFalse(Payment.objects.exists())
