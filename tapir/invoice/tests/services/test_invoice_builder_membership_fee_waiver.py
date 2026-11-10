import datetime
from decimal import Decimal

from tapir.associations.tests.factories import (
    AssociationMembershipFactory,
    AssociationMembershipTypeFactory,
    AssociationMembershipTypePriceFactory,
)
from tapir.invoice.config import (
    INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP,
    INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
)
from tapir.invoice.models import Invoice, InvoiceItem
from tapir.invoice.services.invoice_builder import InvoiceBuilder
from tapir.payments.services.month_payment_builder_association_membership import (
    MonthPaymentBuilderAssociationMembership,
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
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone

PERIOD_START = datetime.date(year=2026, month=1, day=1)
PERIOD_END = datetime.date(year=2026, month=1, day=31)
GROWING_PERIOD_END = datetime.date(year=2026, month=12, day=31)


class TestInvoiceBuilderMembershipFeeWaiver(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, datetime.datetime(year=2026, month=1, day=15))
        self._set_parameter(ParameterKeys.PAYMENT_START_DATE, PERIOD_START)
        self._set_parameter(
            ParameterKeys.ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS, True
        )
        self._set_parameter(
            ParameterKeys.INVOICE_ASSOCIATION_MEMBERSHIP_SEPARATE_INVOICE, True
        )
        self.growing_period = GrowingPeriodFactory.create(
            start_date=PERIOD_START, end_date=GROWING_PERIOD_END
        )
        self.membership_type = AssociationMembershipTypeFactory.create()
        AssociationMembershipTypePriceFactory.create(
            type=self.membership_type,
            valid_from=PERIOD_START,
            price=Decimal("10.00"),
        )
        self.product_type = ProductTypeFactory.create(name="Ernteanteile")
        TaxRate.objects.create(
            product_type=self.product_type,
            tax_rate=0.07,
            valid_from=datetime.date(year=2025, month=1, day=1),
        )

    def create_member_with_membership(self):
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type=self.membership_type,
            start_date=PERIOD_START,
            end_date=None,
        )
        return member

    def add_product_contract(self, member):
        SubscriptionFactory.create(
            member=member,
            period=self.growing_period,
            product__type=self.product_type,
            start_date=PERIOD_START,
            end_date=GROWING_PERIOD_END,
        )

    def add_product_payment(self, member):
        PaymentFactory.create(
            mandate_ref__member=member,
            type=self.product_type.name,
            amount=Decimal("20.00"),
            due_date=PERIOD_START,
            subscription_payment_range_start=PERIOD_START,
            subscription_payment_range_end=PERIOD_END,
            transaction=None,
        )

    def save_membership_payments(self):
        payments = MonthPaymentBuilderAssociationMembership.build_payments_for_association_memberships(
            current_month=PERIOD_START,
            cache={},
            generated_payments=set(),
        )
        Payment.objects.bulk_create(payments)
        return payments

    def build_invoices(self):
        return InvoiceBuilder.build_invoices_for_period(
            period_start=PERIOD_START,
            period_end=PERIOD_END,
            cache={},
            invoice_date=PERIOD_START,
        )

    def test_memberWithProduct_getsNoMembershipInvoiceOrItem(self):
        member = self.create_member_with_membership()
        self.add_product_contract(member)
        self.add_product_payment(member)
        self.save_membership_payments()

        result = self.build_invoices()

        self.assertEqual([], result.errors)
        self.assertFalse(
            Invoice.objects.filter(
                member=member, purpose=INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP
            ).exists()
        )
        self.assertFalse(
            InvoiceItem.objects.filter(
                invoice__member=member,
                kind=INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP,
            ).exists()
        )
        self.assertTrue(
            Invoice.objects.filter(
                member=member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
            ).exists()
        )

    def test_memberWithProduct_membershipOnProductInvoiceIsAbsent(self):
        self._set_parameter(
            ParameterKeys.INVOICE_ASSOCIATION_MEMBERSHIP_SEPARATE_INVOICE, False
        )
        member = self.create_member_with_membership()
        self.add_product_contract(member)
        self.add_product_payment(member)
        self.save_membership_payments()

        self.build_invoices()

        invoice = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
        )
        self.assertFalse(
            invoice.items.filter(kind=INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP).exists()
        )

    def test_memberWithoutProduct_stillGetsMembershipInvoice(self):
        member = self.create_member_with_membership()
        self.save_membership_payments()

        self.build_invoices()

        self.assertTrue(
            Invoice.objects.filter(
                member=member, purpose=INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP
            ).exists()
        )
