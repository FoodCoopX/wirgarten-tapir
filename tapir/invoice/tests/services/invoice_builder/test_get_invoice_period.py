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
        "status": Payment.PaymentStatus.OPEN,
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


class TestGetInvoicePeriod(InvoiceBuilderTestBase):
    def test_getInvoicePeriod_monthlyRhythm_isTheCalendarMonth(self):
        member = MemberFactory.create()
        self.set_rhythm(member, MemberPaymentRhythm.Rhythm.MONTHLY)

        period = InvoiceBuilder.get_invoice_period(
            member=member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            reference_date=day(2, 17),
            cache={},
        )

        self.assertEqual(day(2, 1), period.start)
        self.assertEqual(day(2, 28), period.end)

    def test_getInvoicePeriod_quarterlyRhythm_isTheWholeRhythmPeriod(self):
        member = MemberFactory.create()
        self.set_rhythm(member, MemberPaymentRhythm.Rhythm.QUARTERLY)

        period = InvoiceBuilder.get_invoice_period(
            member=member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            reference_date=day(5, 2),
            cache={},
        )

        self.assertEqual(day(4, 1), period.start)
        self.assertEqual(day(6, 30), period.end)

    def test_getInvoicePeriod_firstRhythmStartsMidPeriod_clipsTheStart(self):
        member = MemberFactory.create()
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.SEMIANNUALLY,
            valid_from=day(3, 15),
        )

        period = InvoiceBuilder.get_invoice_period(
            member=member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            reference_date=day(5, 2),
            cache={},
        )

        self.assertEqual(day(3, 15), period.start)
        self.assertEqual(day(6, 30), period.end)
