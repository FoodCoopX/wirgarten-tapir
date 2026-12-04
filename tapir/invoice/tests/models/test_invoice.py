import datetime

from django.db import IntegrityError
from django.db.models import ProtectedError

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_PURPOSE_COOP_SHARES,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_DRAFT,
)
from tapir.invoice.models import Invoice
from tapir.invoice.tests.models.helpers import build_invoice
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoice(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_create_defaultsToDraft(self):
        invoice = build_invoice(MemberFactory.create())

        self.assertEqual(INVOICE_STATUS_DRAFT, invoice.status)
        self.assertIsNone(invoice.number)
        self.assertIsNone(invoice.sent_at)

    def test_sameMemberAndPeriodStartAndPurpose_raisesIntegrityError(self):
        member = MemberFactory.create()
        build_invoice(member, purpose=INVOICE_PURPOSE_COOP_SHARES)

        with self.assertRaises(IntegrityError):
            build_invoice(member, purpose=INVOICE_PURPOSE_COOP_SHARES)

    def test_cancelledAndActiveInvoiceSameMemberPeriodPurpose_isAllowed(self):
        member = MemberFactory.create()
        cancelled = build_invoice(
            member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            status=INVOICE_STATUS_CANCELLED,
        )

        replacement = build_invoice(member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS)

        self.assertEqual(2, Invoice.objects.filter(member=member).count())
        self.assertIsNotNone(cancelled.pk)
        self.assertIsNotNone(replacement.pk)

    def test_twoCancelledInvoicesSameMemberPeriodPurpose_areAllowed(self):
        member = MemberFactory.create()
        build_invoice(
            member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            status=INVOICE_STATUS_CANCELLED,
        )

        second = build_invoice(
            member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            status=INVOICE_STATUS_CANCELLED,
        )

        self.assertEqual(2, Invoice.objects.filter(member=member).count())
        self.assertIsNotNone(second.pk)

    def test_uniqueConstraint_differentPurpose_isAllowed(self):
        member = MemberFactory.create()
        build_invoice(member, purpose=INVOICE_PURPOSE_COOP_SHARES)

        invoice = build_invoice(member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS)

        self.assertEqual(2, Invoice.objects.filter(member=member).count())
        self.assertIsNotNone(invoice.pk)

    def test_growingPeriod_isOptional(self):
        invoice = build_invoice(MemberFactory.create())

        self.assertIsNone(invoice.growing_period)

        growing_period = GrowingPeriodFactory.create()
        invoice_with_period = build_invoice(
            MemberFactory.create(), growing_period=growing_period
        )

        self.assertEqual(growing_period, invoice_with_period.growing_period)

    def test_deletingTheMember_isBlockedWhileInvoicesExist(self):
        member = MemberFactory.create()
        build_invoice(member)

        with self.assertRaises(ProtectedError):
            member.delete()

    def test_creditNote_withoutReferenceTwicePerPeriod_raisesIntegrityError(self):
        member = MemberFactory.create()
        build_invoice(
            member,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            purpose=INVOICE_PURPOSE_CREDITS,
        )

        with self.assertRaises(IntegrityError):
            build_invoice(
                member,
                document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
                purpose=INVOICE_PURPOSE_CREDITS,
            )

    def test_creditNote_differentReference_isAllowed(self):
        member = MemberFactory.create()
        reference = build_invoice(member, document_type=INVOICE_DOCUMENT_TYPE_INVOICE)
        build_invoice(
            member,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            purpose=INVOICE_PURPOSE_CREDITS,
            references_invoice=reference,
        )

        second_reference = build_invoice(
            member,
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            period_start=datetime.date(year=2026, month=2, day=1),
            period_end=datetime.date(year=2026, month=2, day=28),
        )
        build_invoice(
            member,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            purpose=INVOICE_PURPOSE_CREDITS,
            references_invoice=second_reference,
            period_start=datetime.date(year=2026, month=2, day=1),
            period_end=datetime.date(year=2026, month=2, day=28),
        )
        self.assertEqual(
            2,
            Invoice.objects.filter(
                member=member, document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
            ).count(),
        )
