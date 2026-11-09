from django.db import IntegrityError

from tapir.invoice.config import INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
from tapir.invoice.models import InvoiceNumberSequence
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoiceNumberSequence(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_uniqueConstraint_sameYearSameDocumentType_raisesIntegrityError(self):
        InvoiceNumberSequence.objects.create(year=2026, next_value=1)

        with self.assertRaises(IntegrityError):
            InvoiceNumberSequence.objects.create(year=2026, next_value=5)

    def test_uniqueConstraint_differentDocumentType_isAllowed(self):
        InvoiceNumberSequence.objects.create(year=2026, next_value=1)

        sequence = InvoiceNumberSequence.objects.create(
            year=2026,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            next_value=1,
        )

        self.assertEqual(2, InvoiceNumberSequence.objects.filter(year=2026).count())
        self.assertIsNotNone(sequence.pk)
