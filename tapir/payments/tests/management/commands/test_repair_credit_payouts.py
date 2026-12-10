from io import StringIO

from django.core.management import call_command

from tapir.payments.tests.factories import MemberCreditFactory
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestRepairCreditPayouts(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_handle_dryRun_createsNoPayout(self):
        credit = MemberCreditFactory.create()

        out = StringIO()
        call_command("repair_credit_payouts", "--dry-run", stdout=out)

        self.assertIn("Credits without payout: 1", out.getvalue())
        self.assertIn("Dry run: no payout created.", out.getvalue())
        credit.refresh_from_db()
        self.assertIsNone(credit.payout_payment_id)
        self.assertFalse(Payment.objects.exists())

    def test_handle_default_createsThePayout(self):
        credit = MemberCreditFactory.create()

        out = StringIO()
        call_command("repair_credit_payouts", stdout=out)

        self.assertIn("Credits without payout: 1", out.getvalue())
        self.assertIn("Payouts created: 1", out.getvalue())
        credit.refresh_from_db()
        self.assertIsNotNone(credit.payout_payment)
