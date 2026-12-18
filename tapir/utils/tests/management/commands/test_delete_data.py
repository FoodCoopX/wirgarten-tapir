"""The complete data reset removes the documents that protect a member record."""

from unittest.mock import patch

from django.core.management import call_command

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
)
from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_deletion_service import InvoiceDeletionService
from tapir.invoice.tests.factories import InvoiceFactory
from tapir.wirgarten.models import Member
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

    def test_deleteComplete_dryRun_keepsTheInvoices(self):
        member = MemberFactory.create(email="keep-me@example.com")
        invoice = InvoiceFactory.create(
            member=member,
            number="RE-KEEP",
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
        )

        # Without --dry-run the command keeps its default and only reports what it would delete.
        call_command(
            "delete-data",
            "--member-email",
            member.email,
            "--delete-complete",
        )

        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())

    @patch.object(InvoiceDeletionService, "hard_delete_for_data_reset")
    def test_deleteComplete_invoiceDeletionFails_keepsTheMember(
        self, mock_hard_delete_for_data_reset
    ):
        member = MemberFactory.create(email="stuck@example.com")
        InvoiceFactory.create(
            member=member,
            number="RE-STUCK",
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
        )
        mock_hard_delete_for_data_reset.side_effect = RuntimeError("database is busy")

        call_command(
            "delete-data",
            "--member-email",
            member.email,
            "--delete-complete",
            "--dry-run",
            "n",
        )

        self.assertTrue(Member.objects.filter(id=member.id).exists())
