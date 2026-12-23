import datetime
from decimal import Decimal

from django.utils import timezone

from tapir.payments.services.credit_payout_repair_service import (
    CreditPayoutRepairService,
)
from tapir.payments.services.credit_payout_service import CreditPayoutService
from tapir.payments.tests.factories import MemberCreditFactory
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestCreditPayoutRepairService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_repairMissingPayouts_default_createsExactlyOnePayout(self):
        credit = MemberCreditFactory.create(
            amount=Decimal("10.00"),
            due_date=datetime.date(year=2026, month=1, day=31),
        )

        result = CreditPayoutRepairService.repair_missing_payouts(
            dry_run=False, cache={}
        )

        self.assertEqual(1, result.missing)
        self.assertEqual(1, result.repaired)
        credit.refresh_from_db()
        self.assertIsNotNone(credit.payout_payment)
        self.assertEqual(Decimal("-10.00"), credit.payout_payment.amount)
        self.assertEqual("Auszahlung", credit.payout_payment.type)
        self.assertEqual(credit.due_date, credit.payout_payment.due_date)
        self.assertIsNotNone(credit.settled_on)
        self.assertEqual(1, Payment.objects.count())

    def test_repairMissingPayouts_calledTwice_createsNoSecondPayout(self):
        MemberCreditFactory.create()

        CreditPayoutRepairService.repair_missing_payouts(dry_run=False, cache={})
        result = CreditPayoutRepairService.repair_missing_payouts(
            dry_run=False, cache={}
        )

        self.assertEqual(0, result.missing)
        self.assertEqual(0, result.repaired)
        self.assertEqual(1, Payment.objects.count())

    def test_repairMissingPayouts_settledCreditWithoutPayout_createsNoPayout(self):
        credit = MemberCreditFactory.create(settled_on=timezone.now())

        result = CreditPayoutRepairService.repair_missing_payouts(
            dry_run=False, cache={}
        )

        self.assertEqual(0, result.missing)
        self.assertEqual(0, result.repaired)
        credit.refresh_from_db()
        self.assertIsNone(credit.payout_payment_id)
        self.assertFalse(Payment.objects.exists())

    def test_repairMissingPayouts_creditWithExistingPayout_createsNoSecondPayout(self):
        credit = MemberCreditFactory.create()
        existing_payout = CreditPayoutService.create_payout(credit=credit, cache={})

        result = CreditPayoutRepairService.repair_missing_payouts(
            dry_run=False, cache={}
        )

        self.assertEqual(0, result.missing)
        self.assertEqual(0, result.repaired)
        credit.refresh_from_db()
        self.assertEqual(existing_payout.id, credit.payout_payment_id)
        self.assertEqual(1, Payment.objects.count())

    def test_repairMissingPayouts_dryRun_createsNoPayout(self):
        credit = MemberCreditFactory.create()

        result = CreditPayoutRepairService.repair_missing_payouts(
            dry_run=True, cache={}
        )

        self.assertEqual(1, result.missing)
        self.assertEqual(0, result.repaired)
        credit.refresh_from_db()
        self.assertIsNone(credit.payout_payment_id)
        self.assertIsNone(credit.settled_on)
        self.assertFalse(Payment.objects.exists())
