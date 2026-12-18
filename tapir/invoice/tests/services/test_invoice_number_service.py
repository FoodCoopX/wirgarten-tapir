import datetime

from tapir.core.exceptions import TapirImproperlyConfigured
from tapir.invoice.config import INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
from tapir.invoice.models import InvoiceNumberSequence
from tapir.invoice.services.invoice_number_service import InvoiceNumberService
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoiceNumberService(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_getNextNumber_defaultPattern_rendersYearMonthAndPaddedCounter(self):
        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1), cache={}
        )

        self.assertEqual("RE-2026-01-0001", result)

    def test_getNextNumber_secondCall_incrementsTheCounter(self):
        InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1), cache={}
        )

        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 15), cache={}
        )

        self.assertEqual("RE-2026-01-0002", result)

    def test_getNextNumber_nextMonth_keepsTheYearlyCounter(self):
        InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 31), cache={}
        )

        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 2, 1), cache={}
        )

        self.assertEqual("RE-2026-02-0002", result)

    def test_getNextNumber_newYear_resetsTheCounter(self):
        InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1), cache={}
        )

        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2027, 1, 1), cache={}
        )

        self.assertEqual("RE-2027-01-0001", result)

    def test_getNextNumber_resetYearlyDisabled_continuesPreviousYear(self):
        self._set_parameter(ParameterKeys.INVOICE_NUMBER_RESET_YEARLY, False)
        InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1), cache={}
        )
        InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 2), cache={}
        )

        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2027, 1, 1), cache={}
        )

        self.assertEqual("RE-2027-01-0003", result)

    def test_getNextNumber_customPatternPaddingAndStartValue_usesThemForNewSequences(
        self,
    ):
        self._set_parameter(
            ParameterKeys.INVOICE_NUMBER_PATTERN,
            "{YEAR}/{MONTH}/{DAY}-{INVOICE_NUMBER}",
        )
        self._set_parameter(ParameterKeys.INVOICE_NUMBER_ZERO_PAD_LENGTH, 5)
        self._set_parameter(ParameterKeys.INVOICE_NUMBER_START_VALUE, 10)

        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 3, 4), cache={}
        )

        self.assertEqual("2026/03/04-00010", result)

    def test_getNextNumber_calledTwiceForTheSameYear_createsOneSequence(self):
        InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1), cache={}
        )
        InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 2, 1), cache={}
        )

        self.assertEqual(1, InvoiceNumberSequence.objects.filter(year=2026).count())

    def test_getNextNumber_changingThePatternMidYear_appliesToTheNextNumber(self):
        InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1), cache={}
        )
        self._set_parameter(
            ParameterKeys.INVOICE_NUMBER_PATTERN, "VR-{YEAR}-{INVOICE_NUMBER}"
        )

        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 2, 1), cache={}
        )

        self.assertEqual("VR-2026-0002", result)

    def test_getNextNumber_changingThePaddingMidYear_appliesToTheNextNumber(self):
        InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1), cache={}
        )
        self._set_parameter(ParameterKeys.INVOICE_NUMBER_ZERO_PAD_LENGTH, 6)

        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 2), cache={}
        )

        self.assertEqual("RE-2026-01-000002", result)

    def test_getNextNumber_patternWithoutInvoiceNumberToken_raisesImproperlyConfigured(
        self,
    ):
        self._set_parameter(ParameterKeys.INVOICE_NUMBER_PATTERN, "RE-{YEAR}-{MONTH}")

        with self.assertRaises(TapirImproperlyConfigured):
            InvoiceNumberService.get_next_number(
                document_date=datetime.date(2026, 1, 1), cache={}
            )

    def test_getNextNumber_creditNote_usesItsOwnPatternAndSequence(self):
        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1),
            cache={},
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
        )

        self.assertEqual("GU-2026-01-0001", result)
        self.assertEqual(
            1,
            InvoiceNumberSequence.objects.filter(
                year=2026, document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
            ).count(),
        )

    def test_getNextNumber_invoiceAndCreditNote_doNotShareTheCounter(self):
        InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1), cache={}
        )

        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1),
            cache={},
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
        )

        self.assertEqual("GU-2026-01-0001", result)

    def test_getNextNumber_creditNoteUsesItsOwnPattern(self):
        self._set_parameter(
            ParameterKeys.INVOICE_CREDIT_NOTE_NUMBER_PATTERN,
            "GS-{YEAR}-{MONTH}-{INVOICE_NUMBER}",
        )

        result = InvoiceNumberService.get_next_number(
            document_date=datetime.date(2026, 1, 1),
            cache={},
            document_type=INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
        )

        self.assertEqual("GS-2026-01-0001", result)

    def test_buildFormattedNumber_rendersAllTokensAndPadsTheCounter(self):
        result = InvoiceNumberService.build_formatted_number(
            pattern="RE-{YEAR}-{MONTH}-{DAY}-{INVOICE_NUMBER}",
            document_date=datetime.date(2026, 1, 7),
            counter=7,
            zero_pad_length=4,
        )

        self.assertEqual("RE-2026-01-07-0007", result)

    def test_buildFormattedNumber_patternWithoutInvoiceNumberToken_raisesImproperlyConfigured(
        self,
    ):
        with self.assertRaises(TapirImproperlyConfigured):
            InvoiceNumberService.build_formatted_number(
                pattern="RE-{YEAR}",
                document_date=datetime.date(2026, 1, 1),
                counter=7,
                zero_pad_length=4,
            )
