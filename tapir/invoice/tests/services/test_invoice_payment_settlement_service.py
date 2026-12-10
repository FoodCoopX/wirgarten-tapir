import datetime
from decimal import Decimal

from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_payment_settlement_service import (
    ACTION_DELETE,
    ACTION_REDUCE,
    ACTION_REFUND,
    SETTLEMENT_BLOCK_REASON_NEGATIVE_BALANCE,
    SETTLEMENT_BLOCK_REASON_PAYMENT_SHARED,
    InvoicePaymentSettlementService,
    InvoiceSettlementBlocked,
)
from tapir.payments.config import CREDIT_SOURCE_CANCELLATION, PAYMENT_TYPE_CREDIT_PAYOUT
from tapir.payments.models import MemberCredit
from tapir.wirgarten.models import Payment
from tapir.wirgarten.tests.factories import MemberFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

JANUARY_2026 = datetime.date(year=2026, month=1, day=1)


class TestInvoicePaymentSettlementService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        from tapir.wirgarten.parameters import ParameterDefinitions

        ParameterDefinitions().import_definitions(bulk_create=True)

    def build_invoice(
        self,
        member,
        number="RE-SETTLEMENT",
        purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
        status=INVOICE_STATUS_CREATED,
        document_type="invoice",
    ):
        return Invoice.objects.create(
            member=member,
            purpose=purpose,
            document_type=document_type,
            period_start=JANUARY_2026,
            period_end=JANUARY_2026.replace(day=31),
            invoice_date=JANUARY_2026,
            number=number,
            status=status,
        )

    def build_item(self, invoice, payment, amount="100.00"):
        return InvoiceItem.objects.create(
            invoice=invoice,
            payment=payment,
            product_name="Ernteanteil",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal(amount),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal(amount),
            amount_gross=Decimal(amount),
        )

    def build_payment(self, member, amount="100.00", exported=True, status=None):
        if exported:
            return PaymentFactory.create(
                mandate_ref__member=member, amount=Decimal(amount)
            )
        return PaymentFactory.create(
            mandate_ref__member=member,
            amount=Decimal(amount),
            transaction=None,
            status=status or Payment.PaymentStatus.OPEN,
        )

    def test_buildPlan_unexportedPaymentWithMatchingAmount_deletesIt(self):
        member = MemberFactory.create()
        invoice = self.build_invoice(member)
        payment = self.build_payment(member, exported=False)
        self.build_item(invoice, payment)

        plan = InvoicePaymentSettlementService.build_plan(invoice, cache={})

        self.assertEqual(1, len(plan.settlements))
        self.assertEqual(ACTION_DELETE, plan.settlements[0].action)
        InvoicePaymentSettlementService.apply(plan)
        self.assertFalse(Payment.objects.filter(id=payment.id).exists())

    def test_buildPlan_unexportedPaymentWithRemainder_reducesIt(self):
        member = MemberFactory.create()
        invoice = self.build_invoice(member)
        payment = self.build_payment(member, amount="150.00", exported=False)
        self.build_item(invoice, payment, amount="100.00")

        plan = InvoicePaymentSettlementService.build_plan(invoice, cache={})

        self.assertEqual(ACTION_REDUCE, plan.settlements[0].action)
        self.assertEqual(Decimal("50.00"), plan.settlements[0].new_amount)
        InvoicePaymentSettlementService.apply(plan)
        payment.refresh_from_db()
        self.assertEqual(Decimal("50.00"), payment.amount)

    def test_buildPlan_exportedPayment_refundsAndKeepsIt(self):
        member = MemberFactory.create()
        invoice = self.build_invoice(member)
        payment = self.build_payment(member)
        self.build_item(invoice, payment)

        plan = InvoicePaymentSettlementService.build_plan(invoice, cache={})

        self.assertEqual(ACTION_REFUND, plan.settlements[0].action)
        self.assertEqual(Decimal("100.00"), plan.refund_total)
        InvoicePaymentSettlementService.apply(plan)
        self.assertTrue(Payment.objects.filter(id=payment.id).exists())

    def test_buildPlan_paidPayment_refundsAndKeepsIt(self):
        member = MemberFactory.create()
        invoice = self.build_invoice(member)
        payment = self.build_payment(
            member, exported=False, status=Payment.PaymentStatus.PAID
        )
        payment.transaction = None
        payment.save(update_fields=["transaction"])
        self.build_item(invoice, payment)

        plan = InvoicePaymentSettlementService.build_plan(invoice, cache={})

        self.assertEqual(ACTION_REFUND, plan.settlements[0].action)

    def test_buildPlan_sharedPayment_raises(self):
        member = MemberFactory.create()
        invoice = self.build_invoice(member)
        other_invoice = self.build_invoice(
            member,
            number="RE-OTHER",
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS_OUT_OF_SCOPE,
        )
        payment = self.build_payment(member, exported=False)
        self.build_item(invoice, payment)
        self.build_item(other_invoice, payment)

        with self.assertRaises(InvoiceSettlementBlocked) as context:
            InvoicePaymentSettlementService.build_plan(invoice, cache={})

        self.assertEqual(SETTLEMENT_BLOCK_REASON_PAYMENT_SHARED, context.exception.code)

    def test_buildPlan_paymentSmallerThanShare_raises(self):
        member = MemberFactory.create()
        invoice = self.build_invoice(member)
        payment = self.build_payment(member, amount="50.00", exported=False)
        self.build_item(invoice, payment, amount="100.00")

        with self.assertRaises(InvoiceSettlementBlocked) as context:
            InvoicePaymentSettlementService.build_plan(invoice, cache={})

        self.assertEqual(
            SETTLEMENT_BLOCK_REASON_NEGATIVE_BALANCE, context.exception.code
        )

    def test_buildPlan_creditNote_raises(self):
        member = MemberFactory.create()
        credit_note = self.build_invoice(
            member,
            number="GU-SETTLEMENT",
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
        )

        with self.assertRaises(InvoiceSettlementBlocked) as context:
            InvoicePaymentSettlementService.build_plan(credit_note, cache={})

        self.assertEqual("invoice_is_credit_note", context.exception.code)

    def test_createRefundCredit_createsTheCreditAndPayout(self):
        member = MemberFactory.create()
        invoice = self.build_invoice(member, number="RE-REFUND")
        invoice.status = INVOICE_STATUS_CANCELLED
        invoice.save(update_fields=["status"])

        credit = InvoicePaymentSettlementService.create_refund_credit(
            invoice=invoice, amount=Decimal("100.00"), actor=None, cache={}
        )

        self.assertIsNotNone(credit)
        self.assertEqual(CREDIT_SOURCE_CANCELLATION, credit.source)
        self.assertEqual(Decimal("100.00"), credit.amount)
        self.assertIsNotNone(credit.settled_on)
        payout = credit.payout_payment
        self.assertIsNotNone(payout)
        self.assertEqual(PAYMENT_TYPE_CREDIT_PAYOUT, payout.type)
        self.assertEqual(Decimal("-100.00"), payout.amount)
        self.assertEqual(1, MemberCredit.objects.count())
