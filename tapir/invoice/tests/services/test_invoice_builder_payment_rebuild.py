import datetime
from decimal import Decimal

from django.core.management import call_command

from tapir.invoice.models import Invoice, InvoiceNumberSequence
from tapir.invoice.services.invoice_builder import InvoiceBuilder
from tapir.payments.services.subscription_payments_rebuilder import (
    SubscriptionPaymentsRebuilder,
)
from tapir.wirgarten.models import Payment, TaxRate
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    MemberPickupLocationFactory,
    PaymentFactory,
    PaymentTransactionFactory,
    ProductPriceFactory,
    ProductTypeFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone

JANUARY_2017 = datetime.date(year=2017, month=1, day=1)
JULY_2017 = datetime.date(year=2017, month=7, day=1)
END_OF_JULY_2017 = datetime.date(year=2017, month=7, day=31)


class TestInvoiceBuilderPaymentRebuild(TapirIntegrationTest):
    """
    The payment rebuild flows delete the contract payments and create them again. An invoice that
    was created from the payments it was built from must not change.
    """

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        cls._set_parameter(key=ParameterKeys.PAYMENT_START_DATE, value=JANUARY_2017)

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(year=2017, month=7, day=18))

    @staticmethod
    def create_exported_payment_of_july(member, product_type_name: str) -> Payment:
        return PaymentFactory.create(
            transaction=PaymentTransactionFactory.create(
                month=JULY_2017, type=product_type_name
            ),
            type=product_type_name,
            mandate_ref__member=member,
            amount=Decimal("107.00"),
            due_date=datetime.date(year=2017, month=7, day=15),
            subscription_payment_range_start=JULY_2017,
            subscription_payment_range_end=END_OF_JULY_2017,
        )

    @staticmethod
    def build_invoices_of_july(member) -> list[Invoice]:
        return InvoiceBuilder.build_invoices_for_member(
            member=member,
            period_start=JULY_2017,
            period_end=END_OF_JULY_2017,
            cache={},
            invoice_date=JULY_2017,
        )

    @staticmethod
    def take_snapshot(invoice: Invoice) -> tuple:
        invoice.refresh_from_db()
        return (
            invoice.number,
            invoice.status,
            invoice.purpose,
            invoice.period_start,
            invoice.period_end,
            invoice.invoice_date,
            invoice.due_date,
            sorted(
                (
                    item.description,
                    item.kind,
                    item.quantity,
                    item.unit_price_net,
                    item.tax_rate,
                    item.tax_category,
                    item.tax_exemption_reason,
                    item.tax_exemption_reason_code,
                    item.amount_net,
                    item.amount_gross,
                )
                for item in invoice.items.all()
            ),
        )

    def test_rebuildSubscriptionPayments_invoiceExists_invoiceAndItemsAreUnchanged(
        self,
    ):
        subscription = SubscriptionFactory.create(period__start_date=JANUARY_2017)
        TaxRate.objects.create(
            product_type=subscription.product.type,
            tax_rate=0.07,
            valid_from=JANUARY_2017,
        )
        ProductPriceFactory.create(
            product=subscription.product, valid_from=subscription.start_date
        )
        MemberPickupLocationFactory.create(
            member=subscription.member, valid_from=JANUARY_2017
        )
        member = subscription.member
        payment = self.create_exported_payment_of_july(
            member=member, product_type_name=subscription.product.type.name
        )
        invoice = self.build_invoices_of_july(member)[0]
        snapshot_before_rebuild = self.take_snapshot(invoice)

        SubscriptionPaymentsRebuilder.rebuild_subscription_payments(
            from_date=datetime.date(year=2017, month=7, day=3), cache={}
        )

        self.assertFalse(
            Payment.objects.filter(id=payment.id).exists(),
            "The rebuild is expected to delete and replace the payment of July.",
        )
        self.assertEqual(snapshot_before_rebuild, self.take_snapshot(invoice))
        self.assertIsNone(invoice.items.get().payment)
        self.assertEqual(1, Invoice.objects.count())

    def test_buildInvoicesForMember_afterRebuildSubscriptionPayments_createsNoSecondInvoice(
        self,
    ):
        subscription = SubscriptionFactory.create(period__start_date=JANUARY_2017)
        TaxRate.objects.create(
            product_type=subscription.product.type,
            tax_rate=0.07,
            valid_from=JANUARY_2017,
        )
        ProductPriceFactory.create(
            product=subscription.product, valid_from=subscription.start_date
        )
        MemberPickupLocationFactory.create(
            member=subscription.member, valid_from=JANUARY_2017
        )
        member = subscription.member
        self.create_exported_payment_of_july(
            member=member, product_type_name=subscription.product.type.name
        )
        self.build_invoices_of_july(member)
        SubscriptionPaymentsRebuilder.rebuild_subscription_payments(
            from_date=datetime.date(year=2017, month=7, day=3), cache={}
        )

        created = self.build_invoices_of_july(member)

        self.assertEqual([], created)
        self.assertEqual(1, Invoice.objects.filter(member=member).count())
        self.assertEqual(2, InvoiceNumberSequence.objects.get(year=2017).next_value)

    def test_rebuildPaymentHistoryCommand_invoiceExists_invoiceAndItemsAreUnchanged(
        self,
    ):
        GrowingPeriodFactory.create(start_date=JANUARY_2017)
        member = MemberFactory.create()
        product_type = ProductTypeFactory.create(name="Ernteanteile")
        TaxRate.objects.create(
            product_type=product_type, tax_rate=0.07, valid_from=JANUARY_2017
        )
        payment = self.create_exported_payment_of_july(
            member=member, product_type_name=product_type.name
        )
        invoice = self.build_invoices_of_july(member)[0]
        snapshot_before_rebuild = self.take_snapshot(invoice)

        call_command("rebuild_payment_history", "--no-confirm")

        self.assertFalse(Payment.objects.filter(id=payment.id).exists())
        self.assertEqual(snapshot_before_rebuild, self.take_snapshot(invoice))
        self.assertEqual(
            Decimal("107.00"), invoice.items.get().amount_gross, "gross is the snapshot"
        )
        self.assertEqual(1, Invoice.objects.count())
