"""The complete data reset removes the documents that protect a member record."""

from django.core.management import call_command

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
)
from tapir.invoice.models import Invoice
from tapir.invoice.tests.factories import InvoiceFactory
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestDeleteDataCommand(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_deleteComplete_memberWithInvoices_removesInvoicesAndCreditNotes(self):
        member = MemberFactory.create(email="delete-me@example.com")
        invoice = InvoiceFactory.create(
            member=member,
            number="RE-DELETE",
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
        )
        credit_note = InvoiceFactory.create(
            member=member,
            number="GU-DELETE",
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=invoice,
        )

        call_command(
            "delete-data",
            "--member-email",
            member.email,
            "--delete-complete",
            "--dry-run",
            "n",
        )

        self.assertFalse(
            Invoice.objects.filter(id__in=[invoice.id, credit_note.id]).exists()
        )
