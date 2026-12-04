import datetime
from decimal import Decimal
from unittest.mock import patch

from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.invoice.config import (
    INVOICE_TAX_CATEGORY_EXEMPT,
    INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
    INVOICE_TAX_CATEGORY_STANDARD,
    INVOICE_TAX_CATEGORY_ZERO_RATED,
)
from tapir.invoice.services.invoice_tax_service import (
    InvoiceTaxSegment,
    InvoiceTaxService,
)
from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.services.month_payment_builder_association_membership import (
    MonthPaymentBuilderAssociationMembership,
)
from tapir.payments.services.month_payment_builder_delivery_charges import (
    MonthPaymentBuilderDeliveryCharges,
)
from tapir.payments.services.month_payment_builder_solidarity_contributions import (
    MonthPaymentBuilderSolidarityContributions,
)
from tapir.pickup_locations.models import PickupLocationDeliveryCharge
from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.wirgarten.models import Payment, TaxRate
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    PaymentFactory,
    ProductTypeFactory,
    PickupLocationFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

SOLIDARITY_TYPE = (
    MonthPaymentBuilderSolidarityContributions.PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION
)
DELIVERY_CHARGE_TYPE = MonthPaymentBuilderDeliveryCharges.PAYMENT_TYPE_DELIVERY_CHARGE
ASSOCIATION_TYPE = (
    MonthPaymentBuilderAssociationMembership.PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP
)
PRODUCT_TYPE_NAME = "Ernteanteile"


def day(month: int, day_of_month: int = 1) -> datetime.date:
    return datetime.date(year=2026, month=month, day=day_of_month)


class TestInvoiceTaxService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        cls.growing_period = GrowingPeriodFactory.create(start_date=day(1))

    @staticmethod
    def create_product_type(
        tax_rate: float | None = 0.07,
        name: str = PRODUCT_TYPE_NAME,
        tax_category: str = "TAX_RATE",
    ):
        product_type = ProductTypeFactory.create(name=name, tax_category=tax_category)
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

    def set_category(self, key: str, value: str):
        self._set_parameter(key, value)

    def test_getSegments_productCategoryO_returnsOutOfScopeWithoutTaxRate(self):
        member = MemberFactory.create()
        product_type = ProductTypeFactory.create(
            name=PRODUCT_TYPE_NAME, tax_category="O"
        )
        payment = self.create_payment(
            member, product_type.name, "107.00", day(1), day(1, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(1, len(segments))
        self.assertEqual(INVOICE_TAX_CATEGORY_OUT_OF_SCOPE, segments[0].tax_category)
        self.assertEqual(Decimal("0"), segments[0].tax_rate)
        self.assertEqual("VATEX-EU-O", segments[0].exemption_reason_code)

    def test_getSegments_productCategoryTaxRate_usesTheRate(self):
        member = MemberFactory.create()
        product_type = self.create_product_type(tax_rate=0.07)
        payment = self.create_payment(
            member, product_type.name, "107.00", day(1), day(1, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(1, len(segments))
        self.assertEqual(INVOICE_TAX_CATEGORY_STANDARD, segments[0].tax_category)
        self.assertEqual(Decimal("7.00"), segments[0].tax_rate)

    def test_getSegments_productCategoryTaxRateWithoutRate_raises(self):
        member = MemberFactory.create()
        product_type = ProductTypeFactory.create(name=PRODUCT_TYPE_NAME)
        payment = self.create_payment(
            member, product_type.name, "107.00", day(1), day(1, 31)
        )

        with self.assertRaises(TapirImproperlyConfigured):
            InvoiceTaxService.get_segments(member=member, payment=payment, cache={})

    def test_getSegments_solidarityWithConfiguredProductType_usesThatRate(self):
        member = MemberFactory.create()
        reduced = self.create_product_type(tax_rate=0.07, name="Ernteanteile")
        full = self.create_product_type(tax_rate=0.19, name="Eier")
        for product_type in (reduced, full):
            SubscriptionFactory.create(
                member=member, period=self.growing_period, product__type=product_type
            )
        self.set_category(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_TAX_PRODUCT_TYPE,
            reduced.id,
        )
        payment = self.create_payment(
            member, SOLIDARITY_TYPE, "20.00", day(1), day(1, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(1, len(segments))
        self.assertEqual(Decimal("7.00"), segments[0].tax_rate)

    def test_getSegments_solidarityWithoutConfiguredType_usesHighestRate(self):
        member = MemberFactory.create()
        reduced = self.create_product_type(tax_rate=0.07, name="Ernteanteile")
        full = self.create_product_type(tax_rate=0.19, name="Eier")
        for product_type in (reduced, full):
            SubscriptionFactory.create(
                member=member, period=self.growing_period, product__type=product_type
            )
        payment = self.create_payment(
            member, SOLIDARITY_TYPE, "20.00", day(1), day(1, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(1, len(segments))
        self.assertEqual(Decimal("19.00"), segments[0].tax_rate)

    def test_getSegments_solidarityWithoutProductContract_isOutOfScope(self):
        member = MemberFactory.create()
        payment = self.create_payment(
            member, SOLIDARITY_TYPE, "20.00", day(1), day(1, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(1, len(segments))
        self.assertEqual(INVOICE_TAX_CATEGORY_OUT_OF_SCOPE, segments[0].tax_category)
        self.assertEqual("VATEX-EU-O", segments[0].exemption_reason_code)

    def test_getSegments_solidarityWithoutProductContractCategoryS_usesPercent(
        self,
    ):
        member = MemberFactory.create()
        SolidarityContributionFactory.create(
            member=member,
            amount=Decimal("10.00"),
            start_date=day(1),
            end_date=day(1, 31),
        )
        self.set_category(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            "S",
        )
        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT,
            Decimal("7.8"),
        )
        payment = self.create_payment(
            member, SOLIDARITY_TYPE, "20.00", day(1), day(1, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(1, len(segments))
        self.assertEqual(INVOICE_TAX_CATEGORY_STANDARD, segments[0].tax_category)
        self.assertEqual(Decimal("7.80"), segments[0].tax_rate)

    def test_getSegments_solidarityCancellationMidMonth_splits(self):
        member = MemberFactory.create()
        product_type = self.create_product_type(tax_rate=0.07)
        SubscriptionFactory.create(
            member=member,
            period=self.growing_period,
            product__type=product_type,
            start_date=day(1),
            end_date=day(1, 15),
        )
        payment = self.create_payment(
            member, SOLIDARITY_TYPE, "10.00", day(1), day(1, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(2, len(segments))
        self.assertEqual(INVOICE_TAX_CATEGORY_STANDARD, segments[0].tax_category)
        self.assertEqual(day(1, 1), segments[0].start)
        self.assertEqual(day(1, 15), segments[0].end)
        self.assertEqual(INVOICE_TAX_CATEGORY_OUT_OF_SCOPE, segments[1].tax_category)
        self.assertEqual(day(1, 16), segments[1].start)
        self.assertEqual(day(1, 31), segments[1].end)

    def test_getSegments_negativeSolidarityWithoutContract_raises(self):
        member = MemberFactory.create()
        payment = self.create_payment(
            member, SOLIDARITY_TYPE, "-10.00", day(1), day(1, 31)
        )

        with self.assertRaises(TapirImproperlyConfigured):
            InvoiceTaxService.get_segments(member=member, payment=payment, cache={})

    def test_getSegments_coopShares_useConfiguredCategory(self):
        member = MemberFactory.create()
        payment = self.create_payment(
            member, PAYMENT_TYPE_COOP_SHARES, "50.00", due_date=day(1, 10)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(INVOICE_TAX_CATEGORY_OUT_OF_SCOPE, segments[0].tax_category)
        self.assertEqual("VATEX-EU-O", segments[0].exemption_reason_code)

    def test_getSegments_associationMembership_returnsOutOfScope(self):
        member = MemberFactory.create()
        payment = self.create_payment(
            member, ASSOCIATION_TYPE, "12.00", day(1), day(1, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(INVOICE_TAX_CATEGORY_OUT_OF_SCOPE, segments[0].tax_category)
        self.assertEqual("VATEX-EU-O", segments[0].exemption_reason_code)

    @patch.object(
        MonthPaymentBuilderDeliveryCharges,
        "get_billable_delivery_dates_in_range",
        autospec=True,
        return_value={day(1, 10)},
    )
    @patch(
        "tapir.invoice.services.invoice_tax_service.MemberPickupLocationGetter.get_member_pickup_location_id_from_cache",
        autospec=True,
    )
    def test_getSegments_deliveryChargeProductO_returnsOutOfScope(
        self, mock_pickup_location, mock_delivery_dates
    ):
        member = MemberFactory.create()
        pickup_location = PickupLocationFactory.create()
        mock_pickup_location.return_value = pickup_location.id
        product_type = self.create_product_type(tax_rate=None, tax_category="O")
        SubscriptionFactory.create(
            member=member, period=self.growing_period, product__type=product_type
        )
        payment = self.create_payment(
            member,
            DELIVERY_CHARGE_TYPE,
            "5.00",
            day(1),
            day(1, 31),
            pickup_location=pickup_location,
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(INVOICE_TAX_CATEGORY_OUT_OF_SCOPE, segments[0].tax_category)

    @patch.object(
        MonthPaymentBuilderDeliveryCharges,
        "get_billable_delivery_dates_in_range",
        autospec=True,
        return_value={day(1, 10)},
    )
    @patch(
        "tapir.invoice.services.invoice_tax_service.MemberPickupLocationGetter.get_member_pickup_location_id_from_cache",
        autospec=True,
    )
    def test_getSegments_deliveryChargeCategoryOutOfScope_returnsOutOfScope(
        self, mock_pickup_location, mock_delivery_dates
    ):
        member, payment = self.create_delivery_charge_payment(mock_pickup_location)
        self.set_category(ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY, "O")

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(INVOICE_TAX_CATEGORY_OUT_OF_SCOPE, segments[0].tax_category)
        self.assertEqual(Decimal("0"), segments[0].tax_rate)

    @patch.object(
        MonthPaymentBuilderDeliveryCharges,
        "get_billable_delivery_dates_in_range",
        autospec=True,
        return_value={day(1, 10)},
    )
    @patch(
        "tapir.invoice.services.invoice_tax_service.MemberPickupLocationGetter.get_member_pickup_location_id_from_cache",
        autospec=True,
    )
    def test_getSegments_deliveryChargeCategoryTaxRate_usesConfiguredRate(
        self, mock_pickup_location, mock_delivery_dates
    ):
        member, payment = self.create_delivery_charge_payment(mock_pickup_location)
        self.set_category(
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY, "TAX_RATE"
        )
        self._set_parameter(ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT, 19)

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(INVOICE_TAX_CATEGORY_STANDARD, segments[0].tax_category)
        self.assertEqual(Decimal("19.00"), segments[0].tax_rate)

    @patch.object(
        MonthPaymentBuilderDeliveryCharges,
        "get_billable_delivery_dates_in_range",
        autospec=True,
        return_value={day(1, 10)},
    )
    @patch(
        "tapir.invoice.services.invoice_tax_service.MemberPickupLocationGetter.get_member_pickup_location_id_from_cache",
        autospec=True,
    )
    def test_getSegments_deliveryChargeCategoryTaxRateZero_returnsZeroRated(
        self, mock_pickup_location, mock_delivery_dates
    ):
        member, payment = self.create_delivery_charge_payment(mock_pickup_location)
        self.set_category(
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY, "TAX_RATE"
        )
        self._set_parameter(ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT, 0)

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(INVOICE_TAX_CATEGORY_ZERO_RATED, segments[0].tax_category)
        self.assertEqual(Decimal("0"), segments[0].tax_rate)

    @patch.object(
        MonthPaymentBuilderDeliveryCharges,
        "get_billable_delivery_dates_in_range",
        autospec=True,
        return_value={day(1, 10)},
    )
    @patch(
        "tapir.invoice.services.invoice_tax_service.MemberPickupLocationGetter.get_member_pickup_location_id_from_cache",
        autospec=True,
    )
    def test_getSegments_deliveryChargeInvalidRate_raises(
        self, mock_pickup_location, mock_delivery_dates
    ):
        member, payment = self.create_delivery_charge_payment(mock_pickup_location)
        self.set_category(
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY, "TAX_RATE"
        )
        self._set_parameter(ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT, 101)

        with self.assertRaises(TapirImproperlyConfigured):
            InvoiceTaxService.get_segments(member=member, payment=payment, cache={})

    def create_delivery_charge_payment(self, mock_pickup_location):
        member = MemberFactory.create()
        pickup_location = PickupLocationFactory.create()
        mock_pickup_location.return_value = pickup_location.id
        PickupLocationDeliveryCharge.objects.create(
            pickup_location=pickup_location,
            amount=Decimal("3.50"),
            valid_from=day(1),
        )
        product_type = self.create_product_type(tax_rate=0.07)
        SubscriptionFactory.create(
            member=member, period=self.growing_period, product__type=product_type
        )
        payment = self.create_payment(
            member,
            DELIVERY_CHARGE_TYPE,
            "5.00",
            day(1),
            day(1, 31),
            pickup_location=pickup_location,
        )
        return member, payment

    def test_getSegments_deliveryChargeWithoutPickupLocation_raises(self):
        member = MemberFactory.create()
        payment = self.create_payment(
            member, DELIVERY_CHARGE_TYPE, "5.00", day(1), day(1, 31)
        )

        with self.assertRaises(TapirImproperlyConfigured):
            InvoiceTaxService.get_segments(member=member, payment=payment, cache={})

    def test_getSegments_solidarityYearlyPayment_sumsTheWholeYear(self):
        member = MemberFactory.create()
        product_type = self.create_product_type(tax_rate=0.07)
        SubscriptionFactory.create(
            member=member,
            period=self.growing_period,
            product__type=product_type,
            start_date=day(1),
            end_date=day(12, 31),
        )
        SolidarityContributionFactory.create(
            member=member,
            amount=Decimal("10.00"),
            start_date=day(1),
            end_date=day(12, 31),
        )
        payment = self.create_payment(
            member, SOLIDARITY_TYPE, "120.00", day(1), day(12, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(1, len(segments))
        self.assertEqual(INVOICE_TAX_CATEGORY_STANDARD, segments[0].tax_category)
        self.assertEqual(Decimal("7.00"), segments[0].tax_rate)
        self.assertEqual(day(1), segments[0].start)
        self.assertEqual(day(12, 31), segments[0].end)
        self.assertEqual(
            Decimal("120.000000"), segments[0].weight.quantize(Decimal("0.000001"))
        )

    def test_getSegments_solidaritySeveralContractsWithRateChange_splitsAtTheRateChange(
        self,
    ):
        member = MemberFactory.create()
        reduced = self.create_product_type(tax_rate=0.07, name="Ernteanteile")
        full = self.create_product_type(tax_rate=0.19, name="Eier")
        for product_type in (reduced, full):
            SubscriptionFactory.create(
                member=member,
                period=self.growing_period,
                product__type=product_type,
                start_date=day(1),
                end_date=day(12, 31),
            )
        TaxRate.objects.create(product_type=full, tax_rate=0.07, valid_from=day(7, 15))
        payment = self.create_payment(
            member, SOLIDARITY_TYPE, "240.00", day(1), day(12, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(2, len(segments))
        self.assertEqual(Decimal("19.00"), segments[0].tax_rate)
        self.assertEqual(day(1), segments[0].start)
        self.assertEqual(day(7, 14), segments[0].end)
        self.assertEqual(Decimal("7.00"), segments[1].tax_rate)
        self.assertEqual(day(7, 15), segments[1].start)
        self.assertEqual(day(12, 31), segments[1].end)
        self.assertEqual(
            Decimal("12.000000"),
            sum(segment.weight for segment in segments).quantize(Decimal("0.000001")),
        )

    def test_getSegments_solidarityCancellationMidYear_splitsAtTheCancellation(self):
        member = MemberFactory.create()
        product_type = self.create_product_type(tax_rate=0.07)
        SubscriptionFactory.create(
            member=member,
            period=self.growing_period,
            product__type=product_type,
            start_date=day(1),
            end_date=day(6, 15),
        )
        payment = self.create_payment(
            member, SOLIDARITY_TYPE, "240.00", day(1), day(12, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(2, len(segments))
        self.assertEqual(INVOICE_TAX_CATEGORY_STANDARD, segments[0].tax_category)
        self.assertEqual(day(1), segments[0].start)
        self.assertEqual(day(6, 15), segments[0].end)
        self.assertEqual(INVOICE_TAX_CATEGORY_OUT_OF_SCOPE, segments[1].tax_category)
        self.assertEqual(day(6, 16), segments[1].start)
        self.assertEqual(day(12, 31), segments[1].end)
        self.assertEqual(
            Decimal("12.000000"),
            sum(segment.weight for segment in segments).quantize(Decimal("0.000001")),
        )

    def test_getSegments_productYearlyPaymentWithMidMonthEnd_weighsTheHalfMonth(self):
        member = MemberFactory.create()
        product_type = self.create_product_type(tax_rate=0.07)
        SubscriptionFactory.create(
            member=member,
            period=self.growing_period,
            product__type=product_type,
            start_date=day(1),
            end_date=day(6, 15),
        )
        payment = self.create_payment(
            member, product_type.name, "107.00", day(1), day(12, 31)
        )

        segments = InvoiceTaxService.get_segments(
            member=member, payment=payment, cache={}
        )

        self.assertEqual(1, len(segments))
        self.assertEqual(day(1), segments[0].start)
        self.assertEqual(day(12, 31), segments[0].end)
        self.assertEqual(Decimal("5.5"), segments[0].weight)

    def test_getAmountShares_sumsExactlyToThePaymentAmount(self):
        segments = [
            InvoiceTaxSegment(
                start=day(1),
                end=day(1, 15),
                tax_category=INVOICE_TAX_CATEGORY_STANDARD,
                tax_rate=Decimal("7.00"),
                exemption_reason="",
                exemption_reason_code="",
                weight=Decimal("15") / Decimal("31"),
            ),
            InvoiceTaxSegment(
                start=day(1, 16),
                end=day(1, 31),
                tax_category=INVOICE_TAX_CATEGORY_OUT_OF_SCOPE,
                tax_rate=Decimal("0"),
                exemption_reason="Nicht steuerbar",
                exemption_reason_code="VATEX-EU-O",
                weight=Decimal("16") / Decimal("31"),
            ),
        ]

        shares = InvoiceTaxService.get_amount_shares(
            amount_gross=Decimal("10.00"), segments=segments
        )

        self.assertEqual(Decimal("10.00"), sum(share for _, share in shares))
        self.assertEqual(Decimal("4.84"), shares[0][1])
        self.assertEqual(Decimal("5.16"), shares[1][1])
