from django.core.exceptions import ValidationError

from tapir.invoice.services.invoice_mail_schedule import InvoiceMailSchedule
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestValidateTime(TapirIntegrationTest):
    def test_validateTime_validTime_isAccepted(self):
        for value in ("00:00", "07:00", "23:59"):
            with self.subTest(value=value):
                InvoiceMailSchedule.validate_time(value)

    def test_validateTime_invalidTime_raisesValidationError(self):
        for value in ("7:00", "07:0", "24:00", "07:60", "07.00", "abends", ""):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    InvoiceMailSchedule.validate_time(value)
