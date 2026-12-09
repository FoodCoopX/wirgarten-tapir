import datetime
from decimal import Decimal

from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.invoice.config import (
    INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP,
    INVOICE_ITEM_KIND_COOP_SHARES,
    INVOICE_ITEM_KIND_DELIVERY_CHARGE,
    INVOICE_ITEM_KIND_PRODUCT,
    INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION,
    INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP,
    INVOICE_PURPOSE_COOP_SHARES,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_DRAFT,
)
from tapir.invoice.models import Invoice, InvoiceNumberSequence
from tapir.invoice.services.invoice_builder import (
    InvoiceBuilder,
    InvoicePeriod,
)
from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.services.month_payment_builder_association_membership import (
    MonthPaymentBuilderAssociationMembership,
)
from tapir.payments.services.month_payment_builder_delivery_charges import (
    MonthPaymentBuilderDeliveryCharges,
)
from tapir.payments.services.month_payment_builder_solidarity_contributions import (
    MonthPaymentBuilderSolidarityContributions,
)
from tapir.wirgarten.models import Payment, TaxRate
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    PaymentFactory,
    PaymentTransactionFactory,
    ProductTypeFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone

SOLIDARITY_TYPE = (
    MonthPaymentBuilderSolidarityContributions.PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION
)
DELIVERY_CHARGE_TYPE = MonthPaymentBuilderDeliveryCharges.PAYMENT_TYPE_DELIVERY_CHARGE
ASSOCIATION_TYPE = (
    MonthPaymentBuilderAssociationMembership.PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP
)
PRODUCT_TYPE_NAME = "Ernteanteile"
INVOICE_DATE = datetime.date(year=2026, month=3, day=1)


def day(month: int, day_of_month: int = 1) -> datetime.date:
    return datetime.date(year=2026, month=month, day=day_of_month)


def create_payment(
    member,
    payment_type: str,
    amount: str,
    range_start: datetime.date | None = None,
    range_end: datetime.date | None = None,
    **kwargs,
) -> Payment:
    arguments = {
        "mandate_ref__member": member,
        "type": payment_type,
        "amount": Decimal(amount),
        "status": Payment.PaymentStatus.DUE,
        "transaction": None,
        "due_date": range_start,
        "subscription_payment_range_start": range_start,
        "subscription_payment_range_end": range_end,
    }
    arguments.update(kwargs)
    return PaymentFactory.create(**arguments)



from tapir.invoice.tests.services.invoice_builder.helpers import (
    InvoiceBuilderTestBase,
)


class TestBuildInvoice(InvoiceBuilderTestBase):
    def test_buildInvoice_taxRateIsNotAFraction_raisesAndConsumesNoNumber(self):
        member = MemberFactory.create()
        product_type = self.create_product_type(tax_rate=7)
        create_payment(member, product_type.name, "107.00", day(1), day(1, 31))

        with self.assertRaises(TapirImproperlyConfigured):
            InvoiceBuilder.build_invoice(
                member=member,
                purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
                period=InvoicePeriod(
                    start=day(1),
                    end=day(1, 31),
                ),
                invoice_date=INVOICE_DATE,
                cache={},
            )

        self.assertEqual(0, Invoice.objects.count())
        self.assertEqual(0, InvoiceNumberSequence.objects.count())

    def test_buildInvoice_invoiceExists_returnsNoneWithoutANumber(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(1), day(1, 31))
        existing_invoice = Invoice.objects.create(
            member=member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=day(1),
            period_end=day(1, 31),
            invoice_date=day(1),
            number="ALT-1",
            status=INVOICE_STATUS_DRAFT,
        )

        result = InvoiceBuilder.build_invoice(
            member=member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period=InvoicePeriod(
                start=day(1),
                end=day(1, 31),
            ),
            invoice_date=INVOICE_DATE,
            cache={},
        )

        self.assertIsNone(result)
        existing_invoice.refresh_from_db()
        self.assertEqual("ALT-1", existing_invoice.number)
        self.assertEqual(INVOICE_STATUS_DRAFT, existing_invoice.status)
        self.assertEqual(0, existing_invoice.items.count())
        self.assertEqual(0, InvoiceNumberSequence.objects.count())

