import datetime
from decimal import Decimal

from tapir.invoice.config import (
    INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP,
    INVOICE_PURPOSE_COOP_SHARES,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_PURPOSE_SOLIDARITY_WITHOUT_PRODUCT,
)
from tapir.invoice.models import Invoice
from tapir.invoice.services.invoice_builder import InvoiceBuilder
from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.services.month_payment_builder_association_membership import (
    MonthPaymentBuilderAssociationMembership,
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
    ProductTypeFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

SOLIDARITY_TYPE = (
    MonthPaymentBuilderSolidarityContributions.PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION
)
ASSOCIATION_TYPE = (
    MonthPaymentBuilderAssociationMembership.PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP
)
PRODUCT_TYPE_NAME = "Ernteanteile"


def day(month: int, day_of_month: int = 1) -> datetime.date:
    return datetime.date(year=2026, month=month, day=day_of_month)


class TestInvoiceBuilderTaxSplits(TapirIntegrationTest):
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

    @staticmethod
    def create_product_type(tax_rate: float | None = 0.07, name=PRODUCT_TYPE_NAME):
        product_type = ProductTypeFactory.create(name=name)
        if tax_rate is not None:
            TaxRate.objects.create(
                product_type=product_type,
                tax_rate=tax_rate,
                valid_from=datetime.date(year=2025, month=1, day=1),
            )
        return product_type

    @staticmethod
    def create_payment(
        member,
        payment_type: str,
        amount: str,
        range_start: datetime.date | None = None,
        range_end: datetime.date | None = None,
        **kwargs,
    ):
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

    def build(self):
        return InvoiceBuilder.build_invoices_for_member(
            member=self.member,
            period_start=day(1),
            period_end=day(1, 31),
            cache={},
            invoice_date=day(1),
        )

    def test_build_productCategoryO_billsOneOutOfScopeInvoice(self):
        self._set_parameter(ParameterKeys.INVOICE_PRODUCT_CONTRACTS_TAX_CATEGORY, "O")
        product_type = self.create_product_type(tax_rate=None)
        SubscriptionFactory.create(
            member=self.member, period=self.growing_period, product__type=product_type
        )
        self.create_payment(
            self.member, product_type.name, "107.00", day(1), day(1, 31)
        )
        self.create_payment(self.member, SOLIDARITY_TYPE, "10.00", day(1), day(1, 31))

        self.build()

        self.assertEqual(1, Invoice.objects.filter(member=self.member).count())
        invoice = Invoice.objects.get(
            member=self.member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
        )
        self.assertEqual(
            Decimal("117.00"),
            sum(item.amount_gross for item in invoice.items.all()),
        )
        self.assertEqual(
            {"O"},
            set(invoice.items.values_list("tax_category", flat=True)),
        )

    def test_build_taxRateAndSolidarityWithoutContract_splitsIntoTwoDocuments(self):
        product_type = self.create_product_type(tax_rate=0.07)
        SubscriptionFactory.create(
            member=self.member,
            period=self.growing_period,
            product__type=product_type,
            start_date=day(1),
            end_date=day(1, 15),
        )
        self.create_payment(
            self.member, product_type.name, "107.00", day(1), day(1, 31)
        )
        self.create_payment(self.member, SOLIDARITY_TYPE, "10.00", day(1), day(1, 31))

        self.build()

        self.assertEqual(2, Invoice.objects.filter(member=self.member).count())
        product_invoice = Invoice.objects.get(
            member=self.member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
        )
        out_of_scope_invoice = Invoice.objects.get(
            member=self.member,
            purpose=INVOICE_PURPOSE_SOLIDARITY_WITHOUT_PRODUCT,
        )
        self.assertEqual(
            Decimal("117.00"),
            sum(item.amount_gross for item in product_invoice.items.all())
            + sum(item.amount_gross for item in out_of_scope_invoice.items.all()),
        )
        solidarity_on_product = product_invoice.items.get(
            kind="solidarity_contribution"
        )
        self.assertEqual(Decimal("4.84"), solidarity_on_product.amount_gross)
        self.assertEqual("S", solidarity_on_product.tax_category)
        self.assertEqual(
            Decimal("5.16"),
            out_of_scope_invoice.items.get().amount_gross,
        )
        self.assertEqual("O", out_of_scope_invoice.items.get().tax_category)

    def test_build_negativeSolidarityWithProductO_isOutOfScope(self):
        self._set_parameter(ParameterKeys.INVOICE_PRODUCT_CONTRACTS_TAX_CATEGORY, "O")
        product_type = self.create_product_type(tax_rate=None)
        SubscriptionFactory.create(
            member=self.member, period=self.growing_period, product__type=product_type
        )
        self.create_payment(self.member, SOLIDARITY_TYPE, "-10.00", day(1), day(1, 31))

        self.build()

        invoice = Invoice.objects.get(member=self.member)
        item = invoice.items.get()
        self.assertEqual(Decimal("-10.00"), item.amount_gross)
        self.assertEqual("O", item.tax_category)

    def test_build_associationCategoryS7_isTaxableOnItsOwnInvoice(self):
        self._set_parameter(
            ParameterKeys.INVOICE_ASSOCIATION_MEMBERSHIP_SEPARATE_INVOICE, True
        )
        self._set_parameter(
            ParameterKeys.INVOICE_ASSOCIATION_MEMBERSHIP_TAX_CATEGORY, "S_7"
        )
        self.create_payment(self.member, ASSOCIATION_TYPE, "12.00", day(1), day(1, 31))

        self.build()

        invoice = Invoice.objects.get(
            member=self.member, purpose=INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP
        )
        item = invoice.items.get()
        self.assertEqual("S", item.tax_category)
        self.assertEqual(Decimal("7.00"), item.tax_rate)

    def test_build_coopCategoryS19_isTaxableOnItsOwnInvoice(self):
        self._set_parameter(ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY, "S_19")
        self.create_payment(
            self.member, PAYMENT_TYPE_COOP_SHARES, "50.00", due_date=day(1, 10)
        )

        self.build()

        invoice = Invoice.objects.get(
            member=self.member, purpose=INVOICE_PURPOSE_COOP_SHARES
        )
        item = invoice.items.get()
        self.assertEqual("S", item.tax_category)
        self.assertEqual(Decimal("19.00"), item.tax_rate)
