import datetime
from decimal import Decimal

from lxml import etree

from tapir.payments.services.pain_001_xml_string_generator import (
    Pain001XmlStringGenerator,
)
from tapir.payments.config import PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT
from tapir.payments.services.payment_export_builder import PaymentExportBuilder
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MandateReferenceFactory,
    MemberFactory,
    PaymentFactory,
    PaymentTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09"


class TestPaymentExportPayouts(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self._set_parameter(ParameterKeys.SITE_NAME, "Test Solawi")
        self._set_parameter(
            ParameterKeys.PAYMENT_ORGANISATION_IBAN, "DE89370400440532013000"
        )
        self._set_parameter(ParameterKeys.PAYMENT_ORGANISATION_BIC, "COBADEFFXXX")
        self.member = MemberFactory.create(
            first_name="Willie",
            last_name="Wurzel",
            iban="DE89370400440532013000",
            account_owner="Willie Wurzel",
        )
        self.mandate_ref = MandateReferenceFactory.create(member=self.member)

    def test_buildXmlString_payout_isASepaCreditTransfer(self):
        payment = PaymentFactory.create(
            mandate_ref=self.mandate_ref,
            amount=Decimal("-10.00"),
            due_date=datetime.date(year=2026, month=1, day=31),
            type="Auszahlung",
        )

        xml = Pain001XmlStringGenerator.build_xml_string(
            payments=[payment],
            cache={},
            execution_date=datetime.date(year=2026, month=2, day=1),
        )

        root = etree.fromstring(xml)
        payment_info = root.find(f".//{{{NAMESPACE}}}PmtInf")
        self.assertEqual("TRF", payment_info.find(f"{{{NAMESPACE}}}PmtMtd").text)
        self.assertEqual(
            "Test Solawi",
            payment_info.find(f"{{{NAMESPACE}}}Dbtr/{{{NAMESPACE}}}Nm").text,
        )
        self.assertEqual(
            "DE89370400440532013000",
            payment_info.find(
                f"{{{NAMESPACE}}}DbtrAcct/{{{NAMESPACE}}}Id/{{{NAMESPACE}}}IBAN"
            ).text,
        )

        transaction = payment_info.find(f"{{{NAMESPACE}}}CdtTrfTxInf")
        self.assertEqual(
            "10.00",
            transaction.find(f"{{{NAMESPACE}}}Amt/{{{NAMESPACE}}}InstdAmt").text,
        )
        self.assertEqual(
            "Willie Wurzel",
            transaction.find(f"{{{NAMESPACE}}}Cdtr/{{{NAMESPACE}}}Nm").text,
        )
        self.assertEqual(
            "DE89370400440532013000",
            transaction.find(
                f"{{{NAMESPACE}}}CdtrAcct/{{{NAMESPACE}}}Id/{{{NAMESPACE}}}IBAN"
            ).text,
        )

    def test_combinePayoutsByMandateRef_sumsTheNegativePayments(self):
        first = PaymentFactory.create(
            mandate_ref=self.mandate_ref,
            amount=Decimal("-10.00"),
            due_date=datetime.date(year=2026, month=1, day=31),
            type="Auszahlung",
        )
        second = PaymentFactory.create(
            mandate_ref=self.mandate_ref,
            amount=Decimal("-5.00"),
            due_date=datetime.date(year=2026, month=1, day=31),
            type="Auszahlung",
        )

        combined = PaymentExportBuilder.combine_payout_payments_by_mandate_ref(
            [first, second]
        )

        self.assertEqual(1, len(combined))
        payout = combined[self.mandate_ref.ref]
        self.assertEqual(Decimal("-15.00"), payout.amount)
        self.assertEqual("Auszahlung", payout.type)

    def test_splitPayments_payoutsAreTheirOwnGroup(self):
        payout = PaymentFactory.create(
            mandate_ref=self.mandate_ref,
            amount=Decimal("-10.00"),
            due_date=datetime.date(year=2026, month=1, day=31),
            type="Auszahlung",
        )

        (
            contract_payments,
            coop_share_payments,
            deposit_payments,
            payout_payments,
        ) = PaymentExportBuilder.split_payments([payout])

        self.assertEqual([], contract_payments)
        self.assertEqual([], coop_share_payments)
        self.assertEqual([], deposit_payments)
        self.assertEqual([payout], payout_payments)

    def test_shouldExportPayouts_sameMonthInALaterYear_returnsTrue(self):
        PaymentTransactionFactory.create(
            type=PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT,
            month=datetime.date(year=2026, month=3, day=1),
        )

        self.assertFalse(
            PaymentExportBuilder.should_export_payouts(
                reference_date=datetime.date(year=2026, month=3, day=15)
            )
        )
        self.assertTrue(
            PaymentExportBuilder.should_export_payouts(
                reference_date=datetime.date(year=2027, month=3, day=15)
            )
        )
