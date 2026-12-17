import datetime
from decimal import Decimal
from unittest.mock import patch, MagicMock

from lxml import etree

from tapir.payments.services.pain_008_xml_string_generator import (
    Pain008XmlStringGenerator,
    Pain008XmlGlobalException,
)
from tapir.payments.services.payment_export_intended_use_builder import (
    PaymentExportIntendedUseBuilder,
)
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest, mock_timezone


class TestBuildXmlString(TapirUnitTest):
    def setUp(self) -> None:
        self.cache = {}
        mock_parameter_value(
            cache=self.cache, key=ParameterKeys.SITE_NAME, value="Test-site-name"
        )
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_ORGANISATION_IBAN,
            value="DE60500105172436256838",
        )
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_ORGANISATION_BIC,
            value="",
        )
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER,
            value="DE98ZZZ09999999999",
        )
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM,
            value=False,
        )
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_DUE_DAY,
            value=14,
        )

    def test_buildXmlString_default_returnsCorrectString(self):
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )

        payment_1 = PaymentFactory.build(amount=Decimal("75.20"), type="Test type")
        payment_2 = PaymentFactory.build(amount=Decimal("58.3"))

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1, payment_2],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        tree = etree.XML(result_string)

        header = self._get_child("CstmrDrctDbtInitn/GrpHdr", tree)
        self.assertEqual(
            "Tapir-20180213123711000001",
            self._get_child("MsgId", header).text,
        )
        self.assertEqual(
            "2",
            self._get_child("NbOfTxs", header).text,
        )
        self.assertEqual(
            "133.50",
            self._get_child("CtrlSum", header).text,
        )
        self.assertEqual(
            "Test-site-name",
            self._get_child("InitgPty/Nm", header).text,
        )

        payment_information = self._get_child("CstmrDrctDbtInitn/PmtInf", tree)
        self.assertEqual(
            "Tapir-20180213123711000001",
            self._get_child("PmtInfId", payment_information).text,
        )
        self.assertEqual(
            "DD",
            self._get_child("PmtMtd", payment_information).text,
        )
        self.assertEqual(
            "2",
            self._get_child("NbOfTxs", payment_information).text,
        )
        self.assertEqual(
            "133.50",
            self._get_child("CtrlSum", payment_information).text,
        )
        self.assertEqual(
            "2019-09-14",
            self._get_child("ReqdColltnDt", payment_information).text,
        )
        self.assertEqual(
            "Test-site-name",
            self._get_child("Cdtr/Nm", payment_information).text,
        )
        self.assertEqual(
            "DE60500105172436256838",
            self._get_child("CdtrAcct/Id/IBAN", payment_information).text,
        )

        payment_type_information = self._get_child("PmtTpInf", payment_information)
        self.assertEqual(
            "SEPA",
            self._get_child("SvcLvl/Cd", payment_type_information).text,
        )
        self.assertEqual(
            "CORE",
            self._get_child("LclInstrm/Cd", payment_type_information).text,
        )
        self.assertEqual(
            "RCUR",
            self._get_child("SeqTp", payment_type_information).text,
        )

        payments = payment_information.findall("DrctDbtTxInf", namespaces=tree.nsmap)
        self.assertEqual(2, len(payments))

        first_payment = payments[0]
        self.assertEqual(
            "75.20",
            self._get_child("InstdAmt", first_payment).text,
        )
        self.assertEqual(
            payment_1.mandate_ref.ref,
            self._get_child("DrctDbtTx/MndtRltdInf/MndtId", first_payment).text,
        )
        self.assertEqual(
            payment_1.mandate_ref.member.iban,
            self._get_child("DbtrAcct/Id/IBAN", first_payment).text,
        )
        self.assertEqual(
            f"Test-site-name, {payment_1.mandate_ref.member.last_name}, Vertraege",
            self._get_child("RmtInf/Ustrd", first_payment).text,
        )

    @patch.object(PaymentExportIntendedUseBuilder, "build_intended_use", autospec=True)
    def test_buildXmlString_default_returnsCorrectlyConvertedSpecialCharacters(
        self, mock_build_intended_use: MagicMock
    ):
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_INTENDED_USE_ENABLE_CUSTOM,
            value=True,
        )
        mock_build_intended_use.return_value = "Test type & Grün, \t\n René"

        payment_1 = PaymentFactory.build(
            amount=Decimal("75.20"),
            type="Test type & Grün",
            mandate_ref__member__account_owner="Jörg René",
            subscription_payment_range_start=datetime.date(year=2019, month=9, day=17),
        )

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        tree = etree.XML(result_string)

        payment_information = self._get_child("CstmrDrctDbtInitn/PmtInf", tree)

        payments = payment_information.findall("DrctDbtTxInf", namespaces=tree.nsmap)
        self.assertEqual(1, len(payments))

        first_payment = payments[0]
        self.assertEqual(
            "Joerg Rene",
            self._get_child("Dbtr/Nm", first_payment).text,
        )
        self.assertEqual(
            f"Test type und Gruen, Rene",
            self._get_child("RmtInf/Ustrd", first_payment).text,
        )

    @patch.object(PaymentExportIntendedUseBuilder, "build_intended_use", autospec=True)
    def test_buildXmlString_textsContainCarriageReturns_carriageReturnsReplacedBySpaces(
        self, mock_build_intended_use: MagicMock
    ):
        # Regression test for support ticket 278
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )
        mock_build_intended_use.return_value = (
            "Test-site-name\r\nSuhr SOS0139\r\nLetzte Abbuchung"
        )

        payment_1 = PaymentFactory.build(
            amount=Decimal("75.20"),
            mandate_ref__member__account_owner="Jörg\r\nRené",
        )

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        self.assertNotIn(b"#13;", result_string)
        first_payment = self._get_child(
            "CstmrDrctDbtInitn/PmtInf/DrctDbtTxInf", etree.XML(result_string)
        )
        self.assertEqual(
            "Joerg Rene",
            self._get_child("Dbtr/Nm", first_payment).text,
        )
        self.assertEqual(
            "Test-site-name Suhr SOS0139 Letzte Abbuchung",
            self._get_child("RmtInf/Ustrd", first_payment).text,
        )

    @patch.object(PaymentExportIntendedUseBuilder, "build_intended_use", autospec=True)
    def test_buildXmlString_textsContainCharactersOutsideEpcSet_charactersReplaced(
        self, mock_build_intended_use: MagicMock
    ):
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )
        mock_parameter_value(
            cache=self.cache, key=ParameterKeys.SITE_NAME, value="Solawi <Süd> & Co_KG"
        )
        mock_build_intended_use.return_value = "Beitrag #13; 50% für *Gemüse*"

        payment_1 = PaymentFactory.build(
            amount=Decimal("75.20"),
            mandate_ref__member__account_owner="Anna_Lena Müller@home",
        )

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        tree = etree.XML(result_string)
        self.assertEqual(
            "Solawi Sued und Co KG",
            self._get_child("CstmrDrctDbtInitn/GrpHdr/InitgPty/Nm", tree).text,
        )
        payment_information = self._get_child("CstmrDrctDbtInitn/PmtInf", tree)
        self.assertEqual(
            "Solawi Sued und Co KG",
            self._get_child("Cdtr/Nm", payment_information).text,
        )
        first_payment = self._get_child("DrctDbtTxInf", payment_information)
        self.assertEqual(
            "Anna Lena Mueller home",
            self._get_child("Dbtr/Nm", first_payment).text,
        )
        self.assertEqual(
            "Beitrag 13 50 fuer Gemuese",
            self._get_child("RmtInf/Ustrd", first_payment).text,
        )

    def test_buildXmlString_default_debtorNameIsAccountOwner(self):
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )
        payment_1 = PaymentFactory.build(
            amount=Decimal("75.20"),
            mandate_ref__member__first_name="John",
            mandate_ref__member__last_name="Doe",
            mandate_ref__member__account_owner="Jane Doe",
        )

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        self.assertEqual(
            "Jane Doe",
            self._get_child(
                "CstmrDrctDbtInitn/PmtInf/DrctDbtTxInf/Dbtr/Nm",
                etree.XML(result_string),
            ).text,
        )

    def test_buildXmlString_sepaConsentBeforeMidnightUtc_dateOfSignatureIsLocalSepaConsentDate(
        self,
    ):
        payment_1 = PaymentFactory.build(
            amount=Decimal("75.20"),
            mandate_ref__start_ts=datetime.datetime(
                year=2026, month=9, day=29, tzinfo=datetime.UTC
            ),
            mandate_ref__member__sepa_consent=datetime.datetime(
                year=2026, month=2, day=28, hour=23, tzinfo=datetime.UTC
            ),
        )

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        self.assertEqual(
            "2026-03-01",
            self._get_child(
                "CstmrDrctDbtInitn/PmtInf/DrctDbtTxInf/DrctDbtTx/MndtRltdInf/DtOfSgntr",
                etree.XML(result_string),
            ).text,
        )

    def test_buildXmlString_namesLongerThan70Characters_namesTruncatedTo70(self):
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )
        mock_parameter_value(
            cache=self.cache, key=ParameterKeys.SITE_NAME, value="S" * 71
        )
        payment_1 = PaymentFactory.build(
            amount=Decimal("75.20"), mandate_ref__member__account_owner="A" * 71
        )

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        tree = etree.XML(result_string)
        self.assertEqual(
            "S" * 70,
            self._get_child("CstmrDrctDbtInitn/GrpHdr/InitgPty/Nm", tree).text,
        )
        payment_information = self._get_child("CstmrDrctDbtInitn/PmtInf", tree)
        self.assertEqual("S" * 70, self._get_child("Cdtr/Nm", payment_information).text)
        self.assertEqual(
            "A" * 70,
            self._get_child("DrctDbtTxInf/Dbtr/Nm", payment_information).text,
        )

    def test_buildXmlString_mandateReferenceWithDoubleSpace_mandateReferenceExportedUnchanged(
        self,
    ):
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )
        payment_1 = PaymentFactory.build(
            amount=Decimal("75.20"), mandate_ref__ref="abc  DEF/1"
        )

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        self.assertEqual(
            "abc  DEF/1",
            self._get_child(
                "CstmrDrctDbtInitn/PmtInf/DrctDbtTxInf/DrctDbtTx/MndtRltdInf/MndtId",
                etree.XML(result_string),
            ).text,
        )

    def test_buildXmlString_memberIbanHasSpacesAndLowercase_exportContainsNormalizedIban(
        self,
    ):
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )
        payment_1 = PaymentFactory.build(
            amount=Decimal("75.20"),
            mandate_ref__member__iban="de89 3704 0044 0532 0130 00",
        )

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        self.assertEqual(
            "DE89370400440532013000",
            self._get_child(
                "CstmrDrctDbtInitn/PmtInf/DrctDbtTxInf/DbtrAcct/Id/IBAN",
                etree.XML(result_string),
            ).text,
        )

    def test_buildXmlString_organizationIbanHasSpacesAndLowercase_exportContainsNormalizedIban(
        self,
    ):
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_ORGANISATION_IBAN,
            value="de60 5001 0517 2436 2568 38",
        )

        payment_1 = PaymentFactory.build(amount=Decimal("75.20"), type="Test type")

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        tree = etree.XML(result_string)

        payment_information = self._get_child("CstmrDrctDbtInitn/PmtInf", tree)
        self.assertEqual(
            "DE60500105172436256838",
            self._get_child("CdtrAcct/Id/IBAN", payment_information).text,
        )

    def test_buildXmlString_bicNotSetInConfig_setsCreditorInstitutionIdToNotProvided(
        self,
    ):
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_ORGANISATION_BIC,
            value="",
        )

        payment_1 = PaymentFactory.build(amount=Decimal("75.20"), type="Test type")

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        tree = etree.XML(result_string)

        payment_information = self._get_child("CstmrDrctDbtInitn/PmtInf", tree)
        self.assertEqual(
            "NOTPROVIDED",
            self._get_child("CdtrAgt/FinInstnId/Othr/Id", payment_information).text,
        )

    def test_buildXmlString_bicSetInConfig_setsCreditorInstitutionIdToNormalizedBic(
        self,
    ):
        mock_timezone(
            test=self,
            now=datetime.datetime(
                year=2018, month=2, day=13, hour=12, minute=37, second=11, microsecond=1
            ),
        )
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_ORGANISATION_BIC,
            value=" testbic 1234",
        )

        payment_1 = PaymentFactory.build(amount=Decimal("75.20"), type="Test type")

        result_string = Pain008XmlStringGenerator.build_xml_string(
            payments=[payment_1],
            collection_date=datetime.date(year=2019, month=9, day=17),
            cache=self.cache,
        )

        tree = etree.XML(result_string)

        payment_information = self._get_child("CstmrDrctDbtInitn/PmtInf", tree)
        self.assertEqual(
            "TESTBIC1234",
            self._get_child("CdtrAgt/FinInstnId/BICFI", payment_information).text,
        )

    def test_buildXmlString_negativePayment_raisesSinglePaymentError(self):
        payment = PaymentFactory.build(amount=Decimal("-5"))

        with self.assertRaises(Pain008XmlGlobalException):
            Pain008XmlStringGenerator.build_xml_string(
                payments=[payment],
                collection_date=datetime.date(year=2019, month=9, day=17),
                cache=self.cache,
            )

    def test_buildXmlString_zeroPayment_raisesGlobalError(self):
        payment = PaymentFactory.build(amount=Decimal("0"))

        with self.assertRaisesMessage(
            Pain008XmlGlobalException,
            "The value '0.00' is less than the minimum value allowed ('0.01')",
        ):
            Pain008XmlStringGenerator.build_xml_string(
                payments=[payment],
                collection_date=datetime.date(year=2019, month=9, day=17),
                cache=self.cache,
            )

    def test_buildXmlString_missingOrgIban_raisesGlobalError(self):
        payment = PaymentFactory.build(amount=Decimal("10"))
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_ORGANISATION_IBAN,
            value="",
        )

        with self.assertRaisesMessage(
            Pain008XmlGlobalException,
            "Der Parameter 'IBAN der Organisation' muss in der Konfig gesetzt werden",
        ):
            Pain008XmlStringGenerator.build_xml_string(
                payments=[payment],
                collection_date=datetime.date(year=2019, month=9, day=17),
                cache=self.cache,
            )

    def test_buildXmlString_invalidOrgIdentifier_raisesGlobalError(self):
        payment = PaymentFactory.build(amount=Decimal("10"))
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER,
            value="DE98 ZZZ 09999999999",
        )

        with self.assertRaisesMessage(
            Pain008XmlGlobalException,
            "Der Parameter 'Gläubiger-Identifikationsnummer' in der Konfig ist ungültig: 'DE98 ZZZ 09999999999'. "
            "Erwartet wird z.B. 'DE98ZZZ09999999999', ohne Leerzeichen.",
        ):
            Pain008XmlStringGenerator.build_xml_string(
                payments=[payment],
                collection_date=datetime.date(year=2019, month=9, day=17),
                cache=self.cache,
            )

    def test_buildXmlString_missingOrgIdentifier_raisesGlobalError(self):
        payment = PaymentFactory.build(amount=Decimal("10"))
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER,
            value="",
        )

        with self.assertRaisesMessage(
            Pain008XmlGlobalException,
            "Der Parameter 'Gläubiger-Identifikationsnummer' muss in der Konfig gesetzt werden",
        ):
            Pain008XmlStringGenerator.build_xml_string(
                payments=[payment],
                collection_date=datetime.date(year=2019, month=9, day=17),
                cache=self.cache,
            )

    def test_buildXmlString_invalidMemberIban_raisesSGlobalError(self):
        payment = PaymentFactory.build(
            amount=Decimal("10"),
            mandate_ref__member__iban="DE00#INVALID",
            mandate_ref__member__first_name="John",
            mandate_ref__member__last_name="Doe",
            mandate_ref__member__member_no=123,
        )

        with self.assertRaisesMessage(
            Pain008XmlGlobalException,
            "The value 'DE00#INVALID' is not accepted by the pattern",
        ):
            Pain008XmlStringGenerator.build_xml_string(
                payments=[payment],
                collection_date=datetime.date(year=2019, month=9, day=17),
                cache=self.cache,
            )

    @classmethod
    def _get_child(cls, path: str, tree):
        current_node = tree
        for tag in path.split("/"):
            current_node = current_node.find(tag, namespaces=tree.nsmap)
        return current_node
