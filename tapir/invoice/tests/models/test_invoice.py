from django.db import IntegrityError
from django.db.models import ProtectedError

from tapir.invoice.config import (
    INVOICE_PURPOSE_COOP_SHARES,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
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
