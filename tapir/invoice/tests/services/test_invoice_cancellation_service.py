import datetime
from decimal import Decimal

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_ITEM_KIND_PRODUCT,
    INVOICE_TAX_CATEGORY_EXEMPT,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_DRAFT,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.models import (
    Invoice,
    InvoiceCancelledLogEntry,
    InvoiceCreatedLogEntry,
    InvoiceItem,
)
from tapir.invoice.services.invoice_cancellation_service import (
    CANCEL_BLOCK_REASON_CANCELLED,
    CANCEL_BLOCK_REASON_CREDIT_NOTE,
    CANCEL_BLOCK_REASON_HAS_CREDIT_NOTE,
    CANCEL_BLOCK_REASON_PAYMENT_SHARED,
    DELETE_BLOCK_REASON_CREDIT_NOTE,
    DELETE_BLOCK_REASON_PAYMENT_EXPORTED,
    DELETE_BLOCK_REASON_SENT,
    InvoiceCannotBeCancelled,
    InvoiceCannotBeDeleted,
    InvoiceCancellationService,
    InvoiceRefundRequiresCreditNote,
)
from tapir.invoice.services.invoice_number_service import InvoiceNumberService
from tapir.payments.config import (
    CREDIT_SOURCE_CANCELLATION,
    PAYMENT_TYPE_CREDIT_PAYOUT,
)
from tapir.payments.models import MemberCredit
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_today

JANUARY_2026 = datetime.date(year=2026, month=1, day=1)
SENT_AT = datetime.datetime(
    year=2026, month=1, day=5, hour=9, minute=30, tzinfo=datetime.timezone.utc
)


class TestInvoiceCancellationService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def build_invoice(
        self,
        number: str = "RE-2026-01-0001",
        status: str = INVOICE_STATUS_CREATED,
        sent_at: datetime.datetime | None = None,
        purpose: str = INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    ) -> Invoice:
        invoice = Invoice.objects.create(
            member=MemberFactory.create(),
            purpose=purpose,
            period_start=JANUARY_2026,
            period_end=JANUARY_2026.replace(day=31),
            invoice_date=JANUARY_2026,
            number=number,
            status=status,
            sent_at=sent_at,
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            payment=None,
            member_credit=None,
            product_name="Ernteanteil",
            period_text="01.01.2026 – 31.01.2026",
            kind=INVOICE_ITEM_KIND_PRODUCT,
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("100.00"),
            tax_rate=Decimal("7.00"),
            amount_net=Decimal("100.00"),
            amount_gross=Decimal("107.00"),
        )
        return invoice

    def build_credit_note(
        self,
        invoice: Invoice,
        number: str = "GU-2026-02-0001",
        period_start: datetime.date = datetime.date(year=2026, month=2, day=1),
    ) -> Invoice:
        return Invoice.objects.create(
            member=invoice.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=invoice,
            period_start=period_start,
            period_end=period_start.replace(day=28),
            invoice_date=period_start,
            number=number,
            status=INVOICE_STATUS_CREATED,
        )

    def test_canDelete_draftWithoutCreditNote_returnsTrue(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_DRAFT)

        self.assertTrue(InvoiceCancellationService.can_delete(invoice))
        self.assertIsNone(InvoiceCancellationService.get_deletion_block_reason(invoice))

    def test_canDelete_createdWithoutCreditNote_returnsTrue(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)

        self.assertTrue(InvoiceCancellationService.can_delete(invoice))

    def test_canDelete_sent_returnsFalse(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT)

        self.assertFalse(InvoiceCancellationService.can_delete(invoice))
        self.assertEqual(
            DELETE_BLOCK_REASON_SENT,
            InvoiceCancellationService.get_deletion_block_reason(invoice),
        )

    def test_canDelete_cancelledNotSentWithoutCreditNote_returnsTrue(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CANCELLED)

        self.assertTrue(InvoiceCancellationService.can_delete(invoice))
        self.assertIsNone(InvoiceCancellationService.get_deletion_block_reason(invoice))
        self.assertEqual(
            CANCEL_BLOCK_REASON_CANCELLED,
            InvoiceCancellationService.get_cancellation_block_reason(invoice),
        )

    def test_canDelete_cancelledSent_returnsFalse(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CANCELLED, sent_at=SENT_AT)

        self.assertFalse(InvoiceCancellationService.can_delete(invoice))
        self.assertEqual(
            DELETE_BLOCK_REASON_SENT,
            InvoiceCancellationService.get_deletion_block_reason(invoice),
        )

    def test_canDelete_createdWithSentAt_returnsFalse(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED, sent_at=SENT_AT)

        self.assertFalse(InvoiceCancellationService.can_delete(invoice))
        self.assertEqual(
            DELETE_BLOCK_REASON_SENT,
            InvoiceCancellationService.get_deletion_block_reason(invoice),
        )

    def test_canDelete_withCreditNote_returnsFalse(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)
        self.build_credit_note(invoice=invoice)

        self.assertFalse(InvoiceCancellationService.can_delete(invoice))
        self.assertEqual(
            DELETE_BLOCK_REASON_CREDIT_NOTE,
            InvoiceCancellationService.get_deletion_block_reason(invoice),
        )

    def test_cancel_withoutCreditNote_marksCancelledAndKeepsSentAt(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT, sent_at=SENT_AT)

        credit_note = InvoiceCancellationService.cancel(
            invoice=invoice, create_credit_note=False, cache={}
        )

        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertEqual(SENT_AT, invoice.sent_at)
        self.assertFalse(invoice.credit_notes.exists())
        self.assertIsNone(credit_note)

    def test_cancel_writesOneLogEntryPerDocument(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)
        actor = MemberFactory.create(is_superuser=True)

        credit_note = InvoiceCancellationService.cancel(
            invoice=invoice, create_credit_note=True, cache={}, actor=actor
        )

        cancelled_log = InvoiceCancelledLogEntry.objects.get()
        self.assertEqual(invoice.member_id, cancelled_log.user_id)
        self.assertEqual(actor.pk, cancelled_log.actor_id)
        created_log = InvoiceCreatedLogEntry.objects.get()
        self.assertEqual(credit_note.member_id, created_log.user_id)
        self.assertEqual(actor.pk, created_log.actor_id)

    def test_cancel_withCreditNote_createsTheReversedCreditNote(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)

        credit_note = InvoiceCancellationService.cancel(
            invoice=invoice, create_credit_note=True, cache={}
        )

        invoice.refresh_from_db()
        credit_note.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertEqual(INVOICE_DOCUMENT_TYPE_CREDIT_NOTE, credit_note.document_type)
        self.assertEqual(invoice, credit_note.references_invoice)
        self.assertEqual(INVOICE_PURPOSE_CREDITS, credit_note.purpose)
        self.assertEqual(invoice.period_start, credit_note.period_start)
        self.assertEqual(invoice.period_end, credit_note.period_end)
        self.assertEqual(get_today(cache={}), credit_note.invoice_date)
        # The credit note is mailed automatically together with the cancellation, so it is
        # sent right away and not left for the nightly run.
        self.assertEqual(INVOICE_STATUS_SENT, credit_note.status)
        self.assertIsNotNone(credit_note.sent_at)

        original_item = invoice.items.get()
        self.assertEqual(1, credit_note.items.count())
        item = credit_note.items.get()
        self.assertEqual(
            "Storno zu RE-2026-01-0001: Ernteanteil, 01.01.2026 – 31.01.2026",
            item.description,
        )
        self.assertEqual(original_item.kind, item.kind)
        self.assertEqual(original_item.quantity, item.quantity)
        self.assertEqual(original_item.tax_rate, item.tax_rate)
        self.assertEqual(Decimal("-100.00"), item.unit_price_net)
        self.assertEqual(Decimal("-100.00"), item.amount_net)
        self.assertEqual(Decimal("-107.00"), item.amount_gross)
        self.assertIsNone(item.payment)
        self.assertIsNone(item.member_credit)
        self.assertEqual(0, MemberCredit.objects.count())

    def test_cancel_withCreditNote_copiesTheVatClassification(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CREATED)
        original_item = invoice.items.get()
        original_item.tax_category = INVOICE_TAX_CATEGORY_EXEMPT
        original_item.tax_exemption_reason = "Steuerfreie Leistung"
        original_item.tax_exemption_reason_code = "VATEX-EU-132"
        original_item.save()

        credit_note = InvoiceCancellationService.cancel(
            invoice=invoice, create_credit_note=True, cache={}
        )

        copied_item = credit_note.items.get()
        self.assertEqual(INVOICE_TAX_CATEGORY_EXEMPT, copied_item.tax_category)
        self.assertEqual("Steuerfreie Leistung", copied_item.tax_exemption_reason)
        self.assertEqual("VATEX-EU-132", copied_item.tax_exemption_reason_code)

    def test_cancel_withCreditNote_usesTheCreditNoteNumberCircle(self):
        today = get_today(cache={})
        invoice = self.build_invoice(
            number=InvoiceNumberService.get_next_number(document_date=today, cache={})
        )

        credit_note = InvoiceCancellationService.cancel(
            invoice=invoice, create_credit_note=True, cache={}
        )

        self.assertEqual(f"GU-{today.year}-{today.month:02d}-0001", credit_note.number)

    def test_cancel_withCreditNote_keepsSentAt(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT, sent_at=SENT_AT)

        InvoiceCancellationService.cancel(
            invoice=invoice, create_credit_note=True, cache={}
        )

        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)
        self.assertEqual(SENT_AT, invoice.sent_at)
        self.assertEqual(1, invoice.credit_notes.count())

    def test_getCancellationBlockReason_creditNote_returnsCode(self):
        credit_note = self.build_credit_note(invoice=self.build_invoice())

        self.assertEqual(
            CANCEL_BLOCK_REASON_CREDIT_NOTE,
            InvoiceCancellationService.get_cancellation_block_reason(credit_note),
        )

    def test_cancel_cancelled_raises(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_CANCELLED)

        with self.assertRaises(InvoiceCannotBeCancelled) as context:
            InvoiceCancellationService.cancel(
                invoice=invoice, create_credit_note=False, cache={}
            )

        self.assertEqual(CANCEL_BLOCK_REASON_CANCELLED, context.exception.code)

    def test_cancel_creditNote_raises(self):
        credit_note = self.build_credit_note(invoice=self.build_invoice())

        with self.assertRaises(InvoiceCannotBeCancelled) as context:
            InvoiceCancellationService.cancel(
                invoice=credit_note, create_credit_note=False, cache={}
            )

        self.assertEqual(CANCEL_BLOCK_REASON_CREDIT_NOTE, context.exception.code)

    def test_cancel_withExistingCreditNote_raises(self):
        invoice = self.build_invoice(status=INVOICE_STATUS_SENT)
        self.build_credit_note(invoice=invoice)

        with self.assertRaises(InvoiceCannotBeCancelled) as context:
            InvoiceCancellationService.cancel(
                invoice=invoice, create_credit_note=True, cache={}
            )

        self.assertEqual(CANCEL_BLOCK_REASON_HAS_CREDIT_NOTE, context.exception.code)

    def build_invoice_with_payment(
        self, number: str = "RE-2026-01-0002", exported: bool = False
    ):
        invoice = self.build_invoice(number=number)
        if exported:
            payment = PaymentFactory.create(
                mandate_ref__member=invoice.member,
                amount=Decimal("107.00"),
            )
        else:
            payment = PaymentFactory.create(
                mandate_ref__member=invoice.member,
                amount=Decimal("107.00"),
                transaction=None,
                status=Payment.PaymentStatus.OPEN,
            )
        invoice.items.update(payment=payment)
        return invoice, payment

    def test_cancel_unexportedPayment_deletesPaymentAndCreatesNoPayout(self):
        invoice, payment = self.build_invoice_with_payment(exported=False)

        credit_note = InvoiceCancellationService.cancel(
            invoice=invoice, create_credit_note=True, cache={}
        )

        self.assertFalse(Payment.objects.filter(id=payment.id).exists())
        self.assertEqual(0, MemberCredit.objects.count())
        self.assertIsNotNone(credit_note)
        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CANCELLED, invoice.status)

    def test_cancel_exportedPayment_createsRefundCreditAndPayout(self):
        invoice, payment = self.build_invoice_with_payment(exported=True)

        credit_note = InvoiceCancellationService.cancel(
            invoice=invoice, create_credit_note=True, cache={}
        )

        payment.refresh_from_db()
        self.assertTrue(Payment.objects.filter(id=payment.id).exists())
        self.assertEqual(1, MemberCredit.objects.count())
        credit = MemberCredit.objects.get()
        self.assertEqual(CREDIT_SOURCE_CANCELLATION, credit.source)
        self.assertEqual(Decimal("107.00"), credit.amount)
        self.assertEqual(PAYMENT_TYPE_CREDIT_PAYOUT, credit.payout_payment.type)
        self.assertEqual(Decimal("-107.00"), credit.payout_payment.amount)
        self.assertEqual(credit.id, credit_note.items.get().member_credit_id)

    def test_cancel_exportedPaymentWithoutCreditNote_raises(self):
        invoice, payment = self.build_invoice_with_payment(exported=True)

        with self.assertRaises(InvoiceRefundRequiresCreditNote):
            InvoiceCancellationService.cancel(
                invoice=invoice, create_credit_note=False, cache={}
            )

        invoice.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CREATED, invoice.status)
        self.assertEqual(Decimal("107.00"), payment.amount)
        self.assertEqual(0, MemberCredit.objects.count())

    def test_cancel_sharedPayment_raises(self):
        invoice, payment = self.build_invoice_with_payment(exported=False)
        other_invoice = self.build_invoice(
            number="RE-2026-01-0003",
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
        )
        other_invoice.items.update(payment=payment)

        with self.assertRaises(InvoiceCannotBeCancelled) as context:
            InvoiceCancellationService.cancel(
                invoice=invoice, create_credit_note=False, cache={}
            )

        self.assertEqual(CANCEL_BLOCK_REASON_PAYMENT_SHARED, context.exception.code)
        invoice.refresh_from_db()
        self.assertEqual(INVOICE_STATUS_CREATED, invoice.status)

    def test_delete_unexportedPayment_deletesPaymentAndInvoice(self):
        invoice, payment = self.build_invoice_with_payment(exported=False)

        InvoiceCancellationService.delete(invoice=invoice, cache={})

        self.assertFalse(Invoice.objects.filter(id=invoice.id).exists())
        self.assertFalse(Payment.objects.filter(id=payment.id).exists())

    def test_delete_exportedPayment_raisesAndKeepsEverything(self):
        invoice, payment = self.build_invoice_with_payment(exported=True)

        with self.assertRaises(InvoiceCannotBeDeleted) as context:
            InvoiceCancellationService.delete(invoice=invoice, cache={})

        self.assertEqual(DELETE_BLOCK_REASON_PAYMENT_EXPORTED, context.exception.code)
        self.assertTrue(Invoice.objects.filter(id=invoice.id).exists())
        self.assertTrue(Payment.objects.filter(id=payment.id).exists())
