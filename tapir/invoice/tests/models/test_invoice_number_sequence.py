from django.db import IntegrityError

from tapir.invoice.models import InvoiceNumberSequence
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoiceNumberSequence(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_uniqueConstraint_sameYearTwice_raisesIntegrityError(self):
        InvoiceNumberSequence.objects.create(year=2026, next_value=1)

        with self.assertRaises(IntegrityError):
            InvoiceNumberSequence.objects.create(year=2026, next_value=5)
