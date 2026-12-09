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




class InvoiceBuilderTestBase(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        cls.growing_period = GrowingPeriodFactory.create(start_date=day(1))

    @staticmethod
    def create_product_type(
        tax_rate: float | None = 0.07, name: str = PRODUCT_TYPE_NAME
    ):
        product_type = ProductTypeFactory.create(name=name)
        if tax_rate is not None:
            TaxRate.objects.create(
                product_type=product_type,
                tax_rate=tax_rate,
                valid_from=datetime.date(year=2025, month=1, day=1),
            )
        return product_type

    @staticmethod
    def set_rhythm(member, rhythm: str):
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=rhythm,
            valid_from=datetime.date(year=2025, month=1, day=1),
        )

    @staticmethod
    def build_for_member(member, period_start, period_end):
        return InvoiceBuilder.build_invoices_for_member(
            member=member,
            period_start=period_start,
            period_end=period_end,
            cache={},
            invoice_date=INVOICE_DATE,
        )

