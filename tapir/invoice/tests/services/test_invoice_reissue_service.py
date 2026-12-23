import datetime
from decimal import Decimal
from unittest.mock import patch

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_COOP_SHARES,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_SENT,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_builder import InvoiceBuilder
from tapir.invoice.services.invoice_reissue_service import (
    InvoiceReissueBlocked,
    InvoiceReissueService,
    REISSUE_BLOCK_REASON_AMBIGUOUS_PURPOSE,
    REISSUE_BLOCK_REASON_NO_PAYMENTS,
    REISSUE_BLOCK_REASON_PURPOSE_CONFLICT,
)
from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.services.month_payment_builder_solidarity_contributions import (
    MonthPaymentBuilderSolidarityContributions,
)
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MandateReferenceFactory,
    MemberFactory,
    PaymentFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_today

SOLIDARITY_TYPE = (
    MonthPaymentBuilderSolidarityContributions.PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION
)
JANUARY_2026 = datetime.date(year=2026, month=1, day=1)


def day(month: int, day_of_month: int = 1) -> datetime.date:
    return datetime.date(year=2026, month=month, day=day_of_month)


class TestInvoiceReissueService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        cls.growing_period = GrowingPeriodFactory.create(start_date=day(1))

    def setUp(self):
        super().setUp()
        self.member = MemberFactory.create()
        MemberPaymentRhythm.objects.create(
            member=self.member,
            rhythm=MemberPaymentRhythm.Rhythm.MONTHLY,
            valid_from=datetime.date(year=2025, month=1, day=1),
        )
        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            "E",
        )

    def create_payment(self, amount="10.00", payment_type=SOLIDARITY_TYPE):
        return PaymentFactory.create(
            mandate_ref__member=self.member,
            type=payment_type,
            amount=Decimal(amount),
            due_date=day(1),
            subscription_payment_range_start=day(1),
            subscription_payment_range_end=day(1, 31),
            status=Payment.PaymentStatus.OPEN,
            transaction=None,
        )

    def build(self):
        return InvoiceBuilder.build_invoices_for_member(
            member=self.member,
            period_start=day(1),
            period_end=day(1, 31),
            cache={},
            invoice_date=day(1),
        )

    def test_reissue_unsentInvoice_deletesOldAndCreatesReplacementWithNewCategory(
        self,
    ):
        payment = self.create_payment()
        old_invoice = self.build()[0]
        self.assertEqual(INVOICE_PURPOSE_PRODUCT_CONTRACTS, old_invoice.purpose)
        self.assertEqual("E", old_invoice.items.get().tax_category)
        old_due_date = old_invoice.due_date
        old_number = old_invoice.number

        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            "O",
        )

        cancelled, replacement = InvoiceReissueService.reissue(
            invoice=old_invoice, create_credit_note=True, cache={}
        )

        self.assertIsNone(cancelled)
        self.assertFalse(Invoice.objects.filter(id=old_invoice.id).exists())
        self.assertEqual(
            INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE, replacement.purpose
        )
        item = replacement.items.get()
        self.assertEqual("O", item.tax_category)
        self.assertEqual(Decimal("10.00"), item.amount_gross)
        self.assertEqual(get_today(cache={}), replacement.invoice_date)
        self.assertEqual(old_due_date, replacement.due_date)
        self.assertNotEqual(old_number, replacement.number)
        payment.refresh_from_db()
        self.assertEqual(Decimal("10.00"), payment.amount)
        self.assertIsNone(payment.transaction)

    def test_reissue_sentInvoice_keepsOldCancelledAndCreatesCreditNote(self):
        self.create_payment()
        old_invoice = self.build()[0]
        old_invoice.status = INVOICE_STATUS_SENT
        old_invoice.sent_at = datetime.datetime(
            year=2026, month=1, day=5, tzinfo=datetime.timezone.utc
        )
        old_invoice.save(update_fields=["status", "sent_at"])
        sent_at = old_invoice.sent_at

        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            "O",
        )

        cancelled, replacement = InvoiceReissueService.reissue(
            invoice=old_invoice, create_credit_note=True, cache={}
        )

        old_invoice.refresh_from_db()
        self.assertIsNotNone(cancelled)
        self.assertEqual(INVOICE_STATUS_CANCELLED, old_invoice.status)
        self.assertEqual(sent_at, old_invoice.sent_at)
        self.assertEqual(1, old_invoice.credit_notes.count())
        self.assertEqual(INVOICE_DOCUMENT_TYPE_CREDIT_NOTE, cancelled.document_type)
        self.assertEqual(
            INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE, replacement.purpose
        )
        self.assertEqual("O", replacement.items.get().tax_category)

    def test_reissue_cancelledInvoice_raises(self):
        self.create_payment()
        invoice = self.build()[0]
        invoice.status = INVOICE_STATUS_CANCELLED
        invoice.save(update_fields=["status"])

        with self.assertRaises(InvoiceReissueBlocked) as context:
            InvoiceReissueService.reissue(
                invoice=invoice, create_credit_note=False, cache={}
            )

        self.assertEqual("invoice_cancelled", context.exception.code)

    def test_reissue_creditNote_raises(self):
        self.create_payment()
        invoice = self.build()[0]
        credit_note = Invoice.objects.create(
            member=invoice.member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            references_invoice=invoice,
            period_start=invoice.period_start,
            period_end=invoice.period_end,
            invoice_date=invoice.invoice_date,
            number="GU-20260001",
        )

        with self.assertRaises(InvoiceReissueBlocked) as context:
            InvoiceReissueService.reissue(
                invoice=credit_note, create_credit_note=False, cache={}
            )

        self.assertEqual("invoice_is_credit_note", context.exception.code)

    def test_reissue_invoiceWithoutPaymentLinks_raises(self):
        invoice = Invoice.objects.create(
            member=self.member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=day(1),
            period_end=day(1, 31),
            invoice_date=day(1),
            number="RE-NO-PAYMENT",
            status=INVOICE_STATUS_CREATED,
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            product_name="manual",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("10.00"),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal("10.00"),
            amount_gross=Decimal("10.00"),
        )

        with self.assertRaises(InvoiceReissueBlocked) as context:
            InvoiceReissueService.reissue(
                invoice=invoice, create_credit_note=False, cache={}
            )

        self.assertEqual(REISSUE_BLOCK_REASON_NO_PAYMENTS, context.exception.code)

    def test_reissue_purposeConflict_raises(self):
        self.create_payment()
        invoice = self.build()[0]
        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            "O",
        )
        Invoice.objects.create(
            member=self.member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
            period_start=day(1),
            period_end=day(1, 31),
            invoice_date=day(1),
            number="RE-CONFLICT",
            status=INVOICE_STATUS_CREATED,
        )

        with self.assertRaises(InvoiceReissueBlocked) as context:
            InvoiceReissueService.reissue(
                invoice=invoice, create_credit_note=False, cache={}
            )

        self.assertEqual(REISSUE_BLOCK_REASON_PURPOSE_CONFLICT, context.exception.code)

    def test_reissue_ambiguousPurpose_raises(self):
        self.create_payment()
        invoice = self.build()[0]
        item = InvoiceItem(
            product_name="ambiguous",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("10.00"),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal("10.00"),
            amount_gross=Decimal("10.00"),
        )

        with patch.object(
            InvoiceBuilder, "build_items_for_payments", return_value=[item]
        ), patch.object(
            InvoiceBuilder,
            "get_purposes",
            return_value=[
                INVOICE_PURPOSE_PRODUCT_CONTRACTS,
                INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
            ],
        ):
            with self.assertRaises(InvoiceReissueBlocked) as context:
                InvoiceReissueService.reissue(
                    invoice=invoice, create_credit_note=False, cache={}
                )

        self.assertEqual(REISSUE_BLOCK_REASON_AMBIGUOUS_PURPOSE, context.exception.code)

    def test_reissue_otherInvoicesOfTheMemberRemainUnchanged(self):
        self.create_payment()
        product_invoice = self.build()[0]
        mandate_ref = MandateReferenceFactory.create(member=self.member)
        coop_payment = PaymentFactory.create(
            mandate_ref=mandate_ref,
            type=PAYMENT_TYPE_COOP_SHARES,
            amount=Decimal("50.00"),
            due_date=day(1, 10),
            status=Payment.PaymentStatus.OPEN,
            transaction=None,
            coop_share_transaction=None,
        )
        coop_invoice = Invoice.objects.create(
            member=self.member,
            purpose=INVOICE_PURPOSE_COOP_SHARES,
            period_start=day(1),
            period_end=day(1, 31),
            invoice_date=day(1),
            number="RE-COOP",
            status=INVOICE_STATUS_CREATED,
        )
        InvoiceItem.objects.create(
            invoice=coop_invoice,
            payment=coop_payment,
            product_name="Genossenschaftsanteile",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("50.00"),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal("50.00"),
            amount_gross=Decimal("50.00"),
        )
        coop_snapshot = (
            coop_invoice.number,
            coop_invoice.status,
            list(
                coop_invoice.items.values_list(
                    "product_name", "period_text", "amount_gross"
                )
            ),
        )

        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            "O",
        )
        InvoiceReissueService.reissue(
            invoice=product_invoice, create_credit_note=True, cache={}
        )

        coop_invoice.refresh_from_db()
        self.assertEqual(
            coop_snapshot,
            (
                coop_invoice.number,
                coop_invoice.status,
                list(
                    coop_invoice.items.values_list(
                        "product_name", "period_text", "amount_gross"
                    )
                ),
            ),
        )
