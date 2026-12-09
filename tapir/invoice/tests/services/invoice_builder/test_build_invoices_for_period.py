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


class TestBuildInvoicesForPeriod(InvoiceBuilderTestBase):
    def test_buildInvoicesForPeriod_oneMemberHasInvalidData_othersAreStillBuilt(self):
        broken_member = MemberFactory.create()
        broken_type = self.create_product_type(tax_rate=7, name="Kaputt")
        create_payment(broken_member, broken_type.name, "107.00", day(1), day(1, 31))
        good_member = MemberFactory.create()
        good_type = self.create_product_type(tax_rate=0.07)
        create_payment(good_member, good_type.name, "107.00", day(1), day(1, 31))

        result = InvoiceBuilder.build_invoices_for_period(
            period_start=day(1),
            period_end=day(1, 31),
            cache={},
            invoice_date=INVOICE_DATE,
        )

        self.assertEqual(1, len(result.errors))
        self.assertEqual(
            [good_member.id], [invoice.member_id for invoice in result.created_invoices]
        )
        self.assertFalse(Invoice.objects.filter(member=broken_member).exists())

    def test_buildInvoicesForPeriod_secondRun_createsNothingAndConsumesNoNumber(self):
        product_type = self.create_product_type()
        for _ in range(2):
            member = MemberFactory.create()
            create_payment(member, product_type.name, "107.00", day(1), day(1, 31))

        first_run = InvoiceBuilder.build_invoices_for_period(
            period_start=day(1),
            period_end=day(1, 31),
            cache={},
            invoice_date=INVOICE_DATE,
        )
        next_value_after_first_run = InvoiceNumberSequence.objects.get(
            year=2026
        ).next_value

        second_run = InvoiceBuilder.build_invoices_for_period(
            period_start=day(1),
            period_end=day(1, 31),
            cache={},
            invoice_date=INVOICE_DATE,
        )

        self.assertEqual(2, len(first_run.created_invoices))
        self.assertEqual(
            {"RE-2026-03-0001", "RE-2026-03-0002"},
            {invoice.number for invoice in first_run.created_invoices},
        )
        self.assertEqual([], second_run.created_invoices)
        self.assertEqual([], second_run.errors)
        self.assertEqual(2, Invoice.objects.count())
        self.assertEqual(
            next_value_after_first_run,
            InvoiceNumberSequence.objects.get(year=2026).next_value,
        )

