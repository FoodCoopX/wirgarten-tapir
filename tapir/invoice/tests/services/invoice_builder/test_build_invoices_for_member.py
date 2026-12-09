import datetime
from decimal import Decimal

from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_INVOICE,
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP,
    INVOICE_ITEM_KIND_COOP_SHARES,
    INVOICE_ITEM_KIND_CREDIT,
    INVOICE_ITEM_KIND_DELIVERY_CHARGE,
    INVOICE_ITEM_KIND_PRODUCT,
    INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION,
    INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP,
    INVOICE_PURPOSE_COOP_SHARES,
    INVOICE_PURPOSE_CREDITS,
    INVOICE_PURPOSE_PRODUCT_CONTRACTS,
    INVOICE_STATUS_CANCELLED,
    INVOICE_STATUS_CREATED,
    INVOICE_STATUS_DRAFT,
)
from tapir.invoice.models import Invoice, InvoiceItem, InvoiceNumberSequence
from tapir.invoice.services.invoice_builder import InvoiceBuilder, InvoicePeriod
from tapir.payments.config import (
    CREDIT_SOURCE_ADMIN,
    PAYMENT_TYPE_COOP_SHARES,
    PAYMENT_TYPE_CREDIT_PAYOUT,
)
from tapir.payments.models import MemberCredit, MemberPaymentRhythm
from tapir.payments.services.credit_payout_service import CreditPayoutService
from tapir.payments.services.month_payment_builder_association_membership import (
    MonthPaymentBuilderAssociationMembership,
)
from tapir.payments.services.month_payment_builder_delivery_charges import (
    MonthPaymentBuilderDeliveryCharges,
)
from tapir.payments.services.month_payment_builder_solidarity_contributions import (
    MonthPaymentBuilderSolidarityContributions,
)
from tapir.payments.tests.factories import MemberCreditFactory
from tapir.wirgarten.models import Payment, TaxRate
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MandateReferenceFactory,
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


def create_credit(member, payout_payment=None, **kwargs) -> MemberCredit:
    kwargs.pop("settled_on", None)
    credit = MemberCreditFactory.create(
        member=member, payout_payment=payout_payment, **kwargs
    )
    if payout_payment is None:
        CreditPayoutService.create_payout(credit=credit, cache={})
    return credit


class TestInvoiceBuilder(TapirIntegrationTest):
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

    # --- periods ---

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
            purpose=INVOICE_PURPOSE_COOP_SHARES,
            reference_date=day(5, 2),
            cache={},
        )

        self.assertEqual(day(4, 1), period.start)
        self.assertEqual(day(6, 30), period.end)

    def test_getInvoicePeriod_creditsOfAQuarterlyMember_areMonthly(self):
        member = MemberFactory.create()
        self.set_rhythm(member, MemberPaymentRhythm.Rhythm.QUARTERLY)

        period = InvoiceBuilder.get_invoice_period(
            member=member,
            purpose=INVOICE_PURPOSE_CREDITS,
            reference_date=day(2, 17),
            cache={},
        )

        self.assertEqual(day(2), period.start)
        self.assertEqual(day(2, 28), period.end)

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

    def test_buildInvoicesForMember_firstRhythmStartsMidPeriod_billsItsPayment(self):
        member = MemberFactory.create()
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.SEMIANNUALLY,
            valid_from=day(3, 15),
        )
        product_type = self.create_product_type()
        payment = create_payment(
            member, product_type.name, "29.20", day(3, 15), day(6, 30)
        )

        created = self.build_for_member(member, day(1), day(12, 31))

        self.assertEqual(1, len(created))
        self.assertEqual(day(3, 15), created[0].period_start)
        self.assertEqual(day(6, 30), created[0].period_end)
        self.assertEqual(
            [payment.id], [item.payment_id for item in created[0].items.all()]
        )

    def test_buildInvoicesForMember_monthlyRhythm_createsOneInvoicePerMonth(self):
        member = MemberFactory.create()
        self.set_rhythm(member, MemberPaymentRhythm.Rhythm.MONTHLY)
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(1), day(1, 31))
        create_payment(member, product_type.name, "107.00", day(2), day(2, 28))

        created = self.build_for_member(member, day(1), day(2, 28))

        self.assertEqual(2, len(created))
        invoices = list(Invoice.objects.filter(member=member).order_by("period_start"))
        self.assertEqual(
            [(day(1), day(1, 31)), (day(2), day(2, 28))],
            [(invoice.period_start, invoice.period_end) for invoice in invoices],
        )
        self.assertEqual([1, 1], [invoice.items.count() for invoice in invoices])

    def test_buildInvoicesForMember_quarterlyRhythm_createsOneInvoiceForTheWholeQuarter(
        self,
    ):
        member = MemberFactory.create()
        self.set_rhythm(member, MemberPaymentRhythm.Rhythm.QUARTERLY)
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "321.00", day(1), day(3, 31))

        created = self.build_for_member(member, day(1), day(3, 31))

        self.assertEqual(1, len(created))
        invoice = created[0]
        self.assertEqual(day(1), invoice.period_start)
        self.assertEqual(day(3, 31), invoice.period_end)
        self.assertEqual(self.growing_period, invoice.growing_period)

    def test_buildInvoicesForMember_rangeInsideOfAQuarter_buildsTheWholeQuarterOnce(
        self,
    ):
        member = MemberFactory.create()
        self.set_rhythm(member, MemberPaymentRhythm.Rhythm.QUARTERLY)
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "214.00", day(2), day(3, 31))

        created = self.build_for_member(member, day(2), day(2, 28))

        self.assertEqual(1, len(created))
        self.assertEqual(day(1), created[0].period_start)
        self.assertEqual(day(3, 31), created[0].period_end)

    def test_buildInvoicesForMember_paymentSpansTwoMonths_isOnlyOnTheInvoiceOfItsStart(
        self,
    ):
        member = MemberFactory.create()
        self.set_rhythm(member, MemberPaymentRhythm.Rhythm.MONTHLY)
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "50.00", day(1, 31), day(2, 28))

        created = self.build_for_member(member, day(1), day(2, 28))

        self.assertEqual(1, len(created))
        self.assertEqual(day(1), created[0].period_start)

    def test_buildInvoicesForMember_nothingToBill_createsNothing(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(5), day(5, 31))

        created = self.build_for_member(member, day(1), day(1, 31))

        self.assertEqual([], created)
        self.assertEqual(0, Invoice.objects.count())
        self.assertEqual(0, InvoiceNumberSequence.objects.count())

    def test_buildInvoicesForMember_mixedPaymentTypes_areGroupedByPurpose(self):
        product_type = self.create_product_type()
        member = MemberFactory.create()
        SubscriptionFactory.create(
            member=member, period=self.growing_period, product__type=product_type
        )
        create_payment(member, product_type.name, "107.00", day(1), day(1, 31))
        create_payment(member, SOLIDARITY_TYPE, "-10.00", day(1), day(1, 31))
        create_payment(
            member,
            PAYMENT_TYPE_COOP_SHARES,
            "50.00",
            due_date=day(1, 10),
            instalment_number=2,
        )
        create_payment(member, ASSOCIATION_TYPE, "12.00", day(1), day(1, 31))

        self.build_for_member(member, day(1), day(1, 31))

        self.assertEqual(3, Invoice.objects.filter(member=member).count())
        contracts_invoice = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
        )
        self.assertEqual(
            {
                INVOICE_ITEM_KIND_PRODUCT,
                INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION,
            },
            set(contracts_invoice.items.values_list("kind", flat=True)),
        )
        coop_invoice = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_COOP_SHARES
        )
        self.assertEqual(
            {INVOICE_ITEM_KIND_COOP_SHARES},
            set(coop_invoice.items.values_list("kind", flat=True)),
        )
        association_invoice = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP
        )
        self.assertEqual(
            {INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP},
            set(association_invoice.items.values_list("kind", flat=True)),
        )

    def test_buildInvoicesForMember_associationMembershipSeparate_getsItsOwnInvoice(
        self,
    ):
        member = MemberFactory.create()
        self.create_product_type()
        create_payment(member, PRODUCT_TYPE_NAME, "107.00", day(1), day(1, 31))
        create_payment(member, ASSOCIATION_TYPE, "12.00", day(1), day(1, 31))

        self.build_for_member(member, day(1), day(1, 31))

        self.assertEqual(2, Invoice.objects.filter(member=member).count())
        contracts_invoice = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
        )
        self.assertEqual(
            {INVOICE_ITEM_KIND_PRODUCT},
            set(contracts_invoice.items.values_list("kind", flat=True)),
        )
        association_invoice = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP
        )
        self.assertEqual(
            {INVOICE_ITEM_KIND_ASSOCIATION_MEMBERSHIP},
            set(association_invoice.items.values_list("kind", flat=True)),
        )

    def test_buildInvoicesForMember_negativePayment_isANegativePosition(self):
        member = MemberFactory.create()
        product_type = self.create_product_type(tax_rate=None, tax_category="O")
        SubscriptionFactory.create(
            member=member, period=self.growing_period, product__type=product_type
        )
        create_payment(member, SOLIDARITY_TYPE, "-10.00", day(1), day(1, 31))

        self.build_for_member(member, day(1), day(1, 31))

        item = Invoice.objects.get(member=member).items.get()
        self.assertEqual(Decimal("-10.00"), item.amount_gross)
        self.assertEqual(Decimal("-10.00"), item.amount_net)
        self.assertEqual("O", item.tax_category)

    def test_buildInvoicesForMember_productPayment_describesTheTypeAndThePeriod(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(1), day(1, 31))

        self.build_for_member(member, day(1), day(1, 31))

        item = Invoice.objects.get(member=member).items.get()
        self.assertEqual("Ernteanteile, 01.01.2026 – 31.01.2026", item.description)
        self.assertEqual(Decimal("1.00"), item.quantity)

    def test_buildInvoicesForMember_semiannualProductPayment_countsTheMonths(self):
        member = MemberFactory.create()
        self.set_rhythm(member, MemberPaymentRhythm.Rhythm.SEMIANNUALLY)
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "214.00", day(1), day(6, 30))

        self.build_for_member(member, day(1), day(6, 30))

        item = Invoice.objects.get(member=member).items.get()
        self.assertEqual(Decimal("6.00"), item.quantity)
        self.assertEqual(Decimal("33.33"), item.unit_price_net)
        self.assertEqual(Decimal("200.00"), item.amount_net)
        self.assertEqual(Decimal("214.00"), item.amount_gross)

    def test_buildInvoicesForMember_semiannualSolidarityPayment_countsTheMonths(self):
        member = MemberFactory.create()
        self.set_rhythm(member, MemberPaymentRhythm.Rhythm.SEMIANNUALLY)
        create_payment(member, SOLIDARITY_TYPE, "60.00", day(1), day(6, 30))

        self.build_for_member(member, day(1), day(6, 30))

        item = Invoice.objects.get(member=member).items.get()
        self.assertEqual(Decimal("6.00"), item.quantity)
        self.assertEqual(Decimal("10.00"), item.unit_price_net)
        self.assertEqual(Decimal("60.00"), item.amount_gross)

    def test_buildInvoicesForMember_instalmentOfCoopShares_namesTheInstalmentAndDueDate(
        self,
    ):
        member = MemberFactory.create()
        create_payment(
            member,
            PAYMENT_TYPE_COOP_SHARES,
            "50.00",
            due_date=day(1, 10),
            instalment_number=2,
        )

        self.build_for_member(member, day(1), day(1, 31))

        item = Invoice.objects.get(member=member).items.get()
        self.assertEqual(
            "Genossenschaftsanteile, Rate 2, fällig am 10.01.2026", item.description
        )

    def test_buildInvoicesForMember_credit_isANegativePositionOnItsOwnInvoice(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(2), day(2, 28))
        member_credit = create_credit(
            member,
            due_date=day(2, 28),
            amount=Decimal("10.00"),
            source="Joker",
            comment="Joker eingesetzt für die Abholung am 05.02.2026\nWert: 10 €",
        )

        self.build_for_member(member, day(2), day(2, 28))

        invoice = Invoice.objects.get(member=member, purpose=INVOICE_PURPOSE_CREDITS)
        self.assertEqual(
            (day(2), day(2, 28)), (invoice.period_start, invoice.period_end)
        )
        item = invoice.items.get()
        self.assertEqual(INVOICE_ITEM_KIND_CREDIT, item.kind)
        self.assertEqual(member_credit, item.member_credit)
        self.assertEqual(Decimal("-10.00"), item.amount_gross)
        self.assertEqual(
            "Gutschrift Joker: Joker eingesetzt für die Abholung am 05.02.2026",
            item.description,
        )

    def test_buildInvoicesForMember_creditWithPayoutInAFuturePeriod_isBilled(self):
        mock_timezone(
            test=self, now=datetime.datetime(year=2026, month=1, day=15, hour=12)
        )
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(2), day(2, 28))
        create_credit(
            member,
            due_date=day(2, 28),
            amount=Decimal("10.00"),
            source="Joker",
        )

        self.build_for_member(member, day(2), day(2, 28))

        # A credit with a payout is documented even when its period is still to come: only credits
        # without a payout (already offset) must not get a GU document.
        self.assertTrue(
            Invoice.objects.filter(
                member=member, purpose=INVOICE_PURPOSE_CREDITS
            ).exists()
        )

    def test_buildInvoicesForMember_openCredit_isNeitherBilledNorDeducted(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(2), day(2, 28))
        MemberCreditFactory.create(
            member=member,
            due_date=day(2, 15),
            amount=Decimal("14.26"),
            source=product_type.name,
        )

        self.build_for_member(member, day(2), day(2, 28))

        # An open credit is not redeemed: no GU document and no add-back on the invoice.
        self.assertFalse(
            Invoice.objects.filter(
                member=member, purpose=INVOICE_PURPOSE_CREDITS
            ).exists()
        )
        item = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
        ).items.get()
        self.assertEqual(Decimal("107.00"), item.amount_gross)

    def test_buildInvoicesForMember_creditWithPayoutInAPastPeriod_isStillBilled(self):
        mock_timezone(
            test=self, now=datetime.datetime(year=2026, month=6, day=1, hour=12)
        )
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(2), day(2, 28))
        create_credit(
            member,
            due_date=day(2, 28),
            amount=Decimal("10.00"),
            source="Joker",
        )

        self.build_for_member(member, day(2), day(2, 28))

        # The period is over: the correction document belongs to the past and is still issued.
        credit_note = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_CREDITS
        )
        self.assertEqual(1, credit_note.items.count())

    def test_buildInvoicesForMember_credit_referencesTheInvoiceOfTheSamePeriod(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(2), day(2, 28))
        create_credit(
            member,
            due_date=day(2, 28),
            amount=Decimal("10.00"),
            source=product_type.name,
        )

        self.build_for_member(member, day(2), day(2, 28))

        contracts_invoice = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
        )
        credit_note = Invoice.objects.get(
            member=member, document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        self.assertEqual(INVOICE_PURPOSE_CREDITS, credit_note.purpose)
        self.assertEqual(contracts_invoice, credit_note.references_invoice)
        self.assertTrue(credit_note.number.startswith("GU-2026-03"))

    def test_buildInvoicesForMember_yearlyMember_creditsAreSeparateMonthlyNotes(self):
        member = MemberFactory.create()
        self.set_rhythm(member, MemberPaymentRhythm.Rhythm.YEARLY)
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(1), day(12, 31))
        create_credit(
            member,
            due_date=day(2, 15),
            amount=Decimal("10.00"),
            source=product_type.name,
        )
        create_credit(
            member,
            due_date=day(3, 10),
            amount=Decimal("20.00"),
            source=product_type.name,
        )

        self.build_for_member(member, day(1), day(3, 31))

        yearly_invoice = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
        )
        credit_notes = list(
            Invoice.objects.filter(
                member=member, purpose=INVOICE_PURPOSE_CREDITS
            ).order_by("period_start")
        )

        # The credit notes stay monthly although the member pays yearly - one separate document per
        # month, each referencing the yearly invoice the credits are offset against.
        self.assertEqual(2, len(credit_notes))
        self.assertEqual([day(2), day(3)], [note.period_start for note in credit_notes])
        self.assertEqual(
            [day(2, 28), day(3, 31)], [note.period_end for note in credit_notes]
        )
        for note in credit_notes:
            self.assertEqual(INVOICE_DOCUMENT_TYPE_CREDIT_NOTE, note.document_type)
            self.assertEqual(yearly_invoice, note.references_invoice)

    def test_buildInvoicesForMember_creditWithoutInvoice_isNotCreated(self):
        member = MemberFactory.create()
        MemberCreditFactory.create(
            member=member,
            due_date=day(2, 28),
            amount=Decimal("10.00"),
            source="",
        )

        self.build_for_member(member, day(2), day(2, 28))

        self.assertEqual(0, Invoice.objects.filter(member=member).count())

    def test_buildInvoicesForMember_adminCredit_isLabelledVerwaltung(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(2), day(2, 28))
        create_credit(
            member,
            due_date=day(2, 28),
            amount=Decimal("10.00"),
            source=CREDIT_SOURCE_ADMIN,
        )

        self.build_for_member(member, day(2), day(2, 28))

        credit_note = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_CREDITS
        )
        item = credit_note.items.get()
        self.assertTrue(item.description.startswith("Gutschrift Verwaltung"))

    def test_buildInvoicesForMember_creditIsPaidOutAndTheInvoiceBillsThePayment(
        self,
    ):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        # The payment is the full price; the credit is paid out as its own negative Payment and the
        # GU document corrects the invoice, it does not reduce this payment.
        create_credit(
            member,
            due_date=day(2, 15),
            amount=Decimal("14.26"),
            source=product_type.name,
        )
        create_payment(member, product_type.name, "63.00", day(2), day(2, 28))

        self.build_for_member(member, day(2), day(2, 28))

        contracts_invoice = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
        )
        item = contracts_invoice.items.get(kind=INVOICE_ITEM_KIND_PRODUCT)
        self.assertEqual(Decimal("63.00"), item.amount_gross)
        credit_note = Invoice.objects.get(
            member=member, document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        self.assertEqual(Decimal("-14.26"), credit_note.items.get().amount_gross)

    def test_buildInvoicesForMember_payoutIsOnlyOnTheCreditNote(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        payout = create_payment(
            member, PAYMENT_TYPE_CREDIT_PAYOUT, "-14.26", day(2, 15), day(2, 15)
        )
        create_credit(
            member,
            payout_payment=payout,
            due_date=day(2, 15),
            amount=Decimal("14.26"),
            source=product_type.name,
        )
        create_payment(member, product_type.name, "63.00", day(2), day(2, 28))

        self.build_for_member(member, day(2), day(2, 28))

        contracts_invoice = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
        )
        self.assertEqual(
            [Decimal("63.00")],
            [item.amount_gross for item in contracts_invoice.items.all()],
        )
        credit_note = Invoice.objects.get(
            member=member, document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        )
        self.assertEqual(payout.id, credit_note.items.get().payment_id)

    # --- tax ---

    def test_buildInvoicesForMember_productTypeWithTaxRate_splitsGrossIntoNetAndRate(
        self,
    ):
        member = MemberFactory.create()
        product_type = self.create_product_type(tax_rate=0.07)
        create_payment(member, product_type.name, "107.00", day(1), day(1, 31))

        self.build_for_member(member, day(1), day(1, 31))

        item = Invoice.objects.get(member=member).items.get()
        self.assertEqual(Decimal("7.00"), item.tax_rate)
        self.assertEqual(Decimal("107.00"), item.amount_gross)
        self.assertEqual(Decimal("100.00"), item.amount_net)
        self.assertEqual(Decimal("100.00"), item.unit_price_net)

    def test_buildInvoicesForMember_solidarityWithOneProductType_usesItsTaxRate(self):
        member = MemberFactory.create()
        product_type = self.create_product_type(tax_rate=0.07)
        SubscriptionFactory.create(
            member=member, period=self.growing_period, product__type=product_type
        )
        create_payment(member, SOLIDARITY_TYPE, "20.00", day(1), day(1, 31))

        self.build_for_member(member, day(1), day(1, 31))

        item = Invoice.objects.get(member=member).items.get(
            kind=INVOICE_ITEM_KIND_SOLIDARITY_CONTRIBUTION
        )
        self.assertEqual(Decimal("7.00"), item.tax_rate)
        self.assertEqual(Decimal("18.69"), item.amount_net)

    def test_buildInvoicesForMember_solidarityWithDifferentTaxRates_usesTheHighestRate(
        self,
    ):
        member = MemberFactory.create()
        reduced = self.create_product_type(tax_rate=0.07, name="Ernteanteile")
        full = self.create_product_type(tax_rate=0.19, name="Eier")
        for product_type in (reduced, full):
            SubscriptionFactory.create(
                member=member, period=self.growing_period, product__type=product_type
            )
        create_payment(member, SOLIDARITY_TYPE, "20.00", day(1), day(1, 31))

        self.build_for_member(member, day(1), day(1, 31))

        item = Invoice.objects.get(member=member).items.get()
        self.assertEqual(Decimal("19.00"), item.tax_rate)
        self.assertEqual(Decimal("16.81"), item.amount_net)

    def test_buildInvoicesForMember_coopSharesAndAssociation_haveNoTax(self):
        member = MemberFactory.create()
        create_payment(member, PAYMENT_TYPE_COOP_SHARES, "50.00", due_date=day(1, 10))
        create_payment(member, ASSOCIATION_TYPE, "12.00", day(1), day(1, 31))

        self.build_for_member(member, day(1), day(1, 31))

        # Both are out of scope and each gets its own invoice.
        self.assertEqual(2, Invoice.objects.filter(member=member).count())
        coop_items = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_COOP_SHARES
        ).items.all()
        association_items = Invoice.objects.get(
            member=member, purpose=INVOICE_PURPOSE_ASSOCIATION_MEMBERSHIP
        ).items.all()
        self.assertEqual(1, len(coop_items))
        self.assertEqual(1, len(association_items))
        for item in list(coop_items) + list(association_items):
            self.assertEqual(Decimal("0.00"), item.tax_rate)
            self.assertEqual("O", item.tax_category)
            self.assertEqual(item.amount_gross, item.amount_net)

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

    # --- invoice header, numbers, idempotency ---

    def test_buildInvoicesForMember_newInvoice_isCreatedWithNumberDatesAndStatus(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(1), day(1, 31))

        created = self.build_for_member(member, day(1), day(1, 31))

        invoice = created[0]
        invoice.refresh_from_db()
        self.assertEqual("RE-2026-03-0001", invoice.number)
        self.assertEqual(INVOICE_STATUS_CREATED, invoice.status)
        self.assertEqual(INVOICE_DATE, invoice.invoice_date)
        self.assertEqual(INVOICE_DATE + datetime.timedelta(days=14), invoice.due_date)
        self.assertIsNone(invoice.sent_at)

    def test_buildInvoicesForMember_noInvoiceDate_backfill_datesTheInvoiceToThePeriodStart(
        self,
    ):
        mock_timezone(
            test=self, now=datetime.datetime(year=2026, month=2, day=10, hour=12)
        )
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(1), day(1, 31))

        created = InvoiceBuilder.build_invoices_for_member(
            member=member, period_start=day(1), period_end=day(1, 31), cache={}
        )

        # The invoice belongs to January, not to the February day it was built. Its payment term
        # (14 days by default) runs from that date, and the number is a 2026 number.
        self.assertEqual(day(1), created[0].invoice_date)
        self.assertEqual(day(1, 15), created[0].due_date)
        self.assertTrue(created[0].number.startswith("RE-2026-01"))

    def test_buildInvoicesForMember_noInvoiceDate_periodInTheFuture_keepsToday(self):
        mock_timezone(
            test=self, now=datetime.datetime(year=2026, month=1, day=15, hour=12)
        )
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(2), day(2, 28))

        created = InvoiceBuilder.build_invoices_for_member(
            member=member, period_start=day(2), period_end=day(2, 28), cache={}
        )

        # A payment in advance: the period has not started yet, so the invoice keeps today.
        self.assertEqual(day(1, 15), created[0].invoice_date)
        self.assertEqual(day(1, 29), created[0].due_date)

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

    def test_buildInvoice_invoiceExists_isReturnedUntouchedWithoutANumber(self):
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

    def test_buildInvoicesForMember_newPaymentAfterTheInvoice_isNotAddedToIt(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(1), day(1, 31))
        self.build_for_member(member, day(1), day(1, 31))
        create_payment(member, product_type.name, "10.00", day(1, 20), day(1, 31))

        created = self.build_for_member(member, day(1), day(1, 31))

        self.assertEqual([], created)
        self.assertEqual(1, Invoice.objects.get(member=member).items.count())

    # --- read-only and snapshot ---

    def test_buildInvoicesForMember_exportedPayment_isBilledAndNotChanged(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(
            member,
            product_type.name,
            "107.00",
            day(1),
            day(1, 31),
            status=Payment.PaymentStatus.EXPORTED,
            transaction=PaymentTransactionFactory.create(type=product_type.name),
        )
        payments_before = list(Payment.objects.order_by("id").values())

        self.build_for_member(member, day(1), day(1, 31))

        self.assertEqual(1, Invoice.objects.get(member=member).items.count())
        self.assertEqual(payments_before, list(Payment.objects.order_by("id").values()))

    def test_item_paymentIsDeleted_keepsItsSnapshot(self):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        payment = create_payment(
            member, product_type.name, "107.00", day(1), day(1, 31)
        )
        self.build_for_member(member, day(1), day(1, 31))
        item = Invoice.objects.get(member=member).items.get()
        self.assertEqual(payment, item.payment)

        payment.delete()

        item.refresh_from_db()
        self.assertIsNone(item.payment)
        self.assertEqual(Decimal("107.00"), item.amount_gross)
        self.assertEqual(Decimal("100.00"), item.amount_net)
        self.assertEqual("Ernteanteile, 01.01.2026 – 31.01.2026", item.description)

    # --- existing documents and reissue support ---

    def _create_invoice(
        self, member, number, status, purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS
    ):
        return Invoice.objects.create(
            member=member,
            purpose=purpose,
            period_start=day(1),
            period_end=day(1, 31),
            invoice_date=day(1),
            number=number,
            status=status,
        )

    def test_getExistingDocument_activeAndCancelled_returnsActive(self):
        member = MemberFactory.create()
        self._create_invoice(member, "RE-CANCELLED", INVOICE_STATUS_CANCELLED)
        active = self._create_invoice(member, "RE-ACTIVE", INVOICE_STATUS_CREATED)

        result = InvoiceBuilder._get_existing_document(
            member=member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=day(1),
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            references_invoice=None,
        )

        self.assertEqual(active, result)

    def test_getExistingDocument_onlyCancelled_returnsCancelled(self):
        member = MemberFactory.create()
        cancelled = self._create_invoice(
            member, "RE-CANCELLED", INVOICE_STATUS_CANCELLED
        )

        result = InvoiceBuilder._get_existing_document(
            member=member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period_start=day(1),
            document_type=INVOICE_DOCUMENT_TYPE_INVOICE,
            references_invoice=None,
        )

        self.assertEqual(cancelled, result)

    def test_buildInvoice_dueDateOverride_usesGivenDate(self):
        member = MemberFactory.create()
        item = InvoiceItem(
            product_name="test",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("10.00"),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal("10.00"),
            amount_gross=Decimal("10.00"),
        )
        invoice = InvoiceBuilder.build_invoice(
            member=member,
            purpose=INVOICE_PURPOSE_PRODUCT_CONTRACTS,
            period=InvoicePeriod(start=day(1), end=day(1, 31)),
            invoice_date=day(2),
            due_date=day(2, 15),
            cache={},
            items=[item],
        )

        self.assertIsNotNone(invoice)
        self.assertEqual(day(2, 15), invoice.due_date)

    def test_buildInvoicesForMember_cancelledInvoiceExists_createsNoReplacement(
        self,
    ):
        member = MemberFactory.create()
        product_type = self.create_product_type()
        create_payment(member, product_type.name, "107.00", day(1), day(1, 31))
        invoice = self.build_for_member(member, day(1), day(1, 31))[0]
        invoice.status = INVOICE_STATUS_CANCELLED
        invoice.save(update_fields=["status"])

        created = self.build_for_member(member, day(1), day(1, 31))

        self.assertEqual([], created)
        self.assertEqual(1, Invoice.objects.filter(member=member).count())
        self.assertEqual(
            INVOICE_STATUS_CANCELLED,
            Invoice.objects.get(member=member).status,
        )

    def test_buildItemsForCredits_creditDocumentedByInvoice_isSkipped(self):
        member = MemberFactory.create()
        documented = create_credit(member, due_date=day(1, 31), amount=Decimal("10.00"))
        invoice = Invoice.objects.create(
            member=member,
            purpose=INVOICE_PURPOSE_CREDITS,
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
            period_start=day(1),
            period_end=day(1, 31),
            invoice_date=day(1),
            number="GU-DOCUMENTED",
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            member_credit=documented,
            product_name="Storno",
            quantity=Decimal("1.00"),
            unit_price_net=Decimal("-10.00"),
            tax_rate=Decimal("0.00"),
            amount_net=Decimal("-10.00"),
            amount_gross=Decimal("-10.00"),
        )
        undocumented = create_credit(
            member, due_date=day(1, 31), amount=Decimal("5.00")
        )

        items = InvoiceBuilder._build_items_for_credits(
            member=member,
            period=InvoicePeriod(start=day(1), end=day(1, 31)),
            cache={},
        )

        self.assertEqual([undocumented.id], [item.member_credit_id for item in items])
