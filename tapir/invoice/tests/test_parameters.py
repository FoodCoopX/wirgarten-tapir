from tapir.configuration.models import TapirParameter
from tapir.configuration.parameter import get_parameter_value
from tapir.wirgarten.constants import ParameterCategory
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoiceParameters(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_importDefinitions_createsAllInvoiceParametersInTheInvoiceCategory(self):
        expected_keys = [
            ParameterKeys.INVOICE_ENABLED,
            ParameterKeys.INVOICE_MAIL_SEND_ENABLED,
            ParameterKeys.INVOICE_MAIL_SEND_DAY,
            ParameterKeys.INVOICE_MAIL_SEND_TIME,
            ParameterKeys.INVOICE_RECONCILIATION_ENABLED,
            ParameterKeys.INVOICE_TAX_REGIME,
            ParameterKeys.INVOICE_SECTION_19_EXEMPTION_REASON,
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_TAX_PRODUCT_TYPE,
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT,
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY,
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT,
            ParameterKeys.INVOICE_TAX_EXEMPTION_REASON,
            ParameterKeys.INVOICE_TAX_EXEMPTION_REASON_CODE,
            ParameterKeys.INVOICE_CREDIT_NOTE_NUMBER_PATTERN,
            ParameterKeys.INVOICE_NUMBER_PATTERN,
            ParameterKeys.INVOICE_NUMBER_ZERO_PAD_LENGTH,
            ParameterKeys.INVOICE_NUMBER_START_VALUE,
            ParameterKeys.INVOICE_NUMBER_RESET_YEARLY,
            ParameterKeys.INVOICE_PAYMENT_TERM_DAYS,
            ParameterKeys.INVOICE_PDF_TITLE,
            ParameterKeys.INVOICE_PDF_INTRO_TEXT,
            ParameterKeys.INVOICE_PDF_FOOTER_TEXT,
            ParameterKeys.INVOICE_PDF_PAYMENT_TERMS_TEXT,
            ParameterKeys.INVOICE_PDF_CREDIT_TITLE,
            ParameterKeys.INVOICE_PDF_CREDIT_INTRO_TEXT,
            ParameterKeys.INVOICE_PDF_CREDIT_PAYMENT_TERMS_TEXT,
            ParameterKeys.INVOICE_VAT_ID,
            ParameterKeys.INVOICE_TAX_NUMBER,
        ]

        for key in expected_keys:
            parameter = TapirParameter.objects.get(key=key)
            self.assertEqual(
                ParameterCategory.INVOICE,
                parameter.category,
                f"Parameter {key} is in the wrong category.",
            )

    def test_invoiceEnabled_isOnInTests_andCanBeTurnedOff(self):
        # The parameter's own initial value stays False (see parameter_definitions_invoice, so that a
        # fresh installation does not start invoicing); TapirIntegrationTest turns it on so the
        # feature is exercised by default. This asserts both halves.
        self.assertTrue(
            get_parameter_value(key=ParameterKeys.INVOICE_ENABLED, cache={})
        )

        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

        self.assertFalse(
            get_parameter_value(key=ParameterKeys.INVOICE_ENABLED, cache={})
        )

    def test_invoiceMailSendEnabled_defaultIsTrue(self):
        self.assertTrue(
            get_parameter_value(key=ParameterKeys.INVOICE_MAIL_SEND_ENABLED, cache={})
        )

    def test_invoiceMailSendDay_defaultIsFirstOfMonth(self):
        self.assertEqual(
            0, get_parameter_value(key=ParameterKeys.INVOICE_MAIL_SEND_DAY, cache={})
        )

    def test_invoiceMailSendTime_defaultIsSevenOClock(self):
        self.assertEqual(
            "07:00",
            get_parameter_value(key=ParameterKeys.INVOICE_MAIL_SEND_TIME, cache={}),
        )

    def test_reconciliationEnabled_isOnInTests_andCanBeTurnedOff(self):
        # The parameter's own initial value stays False (see parameter_definitions_invoice); the
        # test base turns it on so the admin page and its sidebar entry are exercised by default.
        self.assertTrue(
            get_parameter_value(
                key=ParameterKeys.INVOICE_RECONCILIATION_ENABLED, cache={}
            )
        )

        self._set_parameter(ParameterKeys.INVOICE_RECONCILIATION_ENABLED, False)

        self.assertFalse(
            get_parameter_value(
                key=ParameterKeys.INVOICE_RECONCILIATION_ENABLED, cache={}
            )
        )

    def test_validateRenderedPdf_isOnInTests_andCanBeTurnedOff(self):
        # The parameter's own initial value stays False (see parameter_definitions_invoice), so a
        # production installation does not depend on a reachable validator; TapirIntegrationTest turns
        # it on, so every invoice an integration test renders is validated. This asserts both halves.
        self.assertTrue(
            get_parameter_value(
                key=ParameterKeys.INVOICE_VALIDATE_RENDERED_PDF, cache={}
            )
        )

        self._set_parameter(ParameterKeys.INVOICE_VALIDATE_RENDERED_PDF, False)

        self.assertFalse(
            get_parameter_value(
                key=ParameterKeys.INVOICE_VALIDATE_RENDERED_PDF, cache={}
            )
        )

    def test_invoiceNumberPattern_defaultPattern(self):
        self.assertEqual(
            "RE-{YEAR}-{MONTH}-{INVOICE_NUMBER}",
            get_parameter_value(key=ParameterKeys.INVOICE_NUMBER_PATTERN, cache={}),
        )

    def test_invoiceCreditNoteNumberPattern_defaultPattern(self):
        self.assertEqual(
            "GU-{YEAR}-{MONTH}-{INVOICE_NUMBER}",
            get_parameter_value(
                key=ParameterKeys.INVOICE_CREDIT_NOTE_NUMBER_PATTERN, cache={}
            ),
        )

    def test_invoiceNumberZeroPadLength_defaultIsFour(self):
        self.assertEqual(
            4,
            get_parameter_value(
                key=ParameterKeys.INVOICE_NUMBER_ZERO_PAD_LENGTH, cache={}
            ),
        )

    def test_invoiceNumberStartValue_defaultIsOne(self):
        self.assertEqual(
            1,
            get_parameter_value(key=ParameterKeys.INVOICE_NUMBER_START_VALUE, cache={}),
        )

    def test_invoiceNumberResetYearly_defaultIsTrue(self):
        self.assertTrue(
            get_parameter_value(key=ParameterKeys.INVOICE_NUMBER_RESET_YEARLY, cache={})
        )

    def test_invoicePaymentTermDays_defaultIsFourteen(self):
        self.assertEqual(
            14,
            get_parameter_value(key=ParameterKeys.INVOICE_PAYMENT_TERM_DAYS, cache={}),
        )

    def test_invoicePdfTitle_defaultIsRechnung(self):
        self.assertEqual(
            "Rechnung",
            get_parameter_value(key=ParameterKeys.INVOICE_PDF_TITLE, cache={}),
        )

    def test_taxRegime_defaultIsStandard(self):
        self.assertEqual(
            "STANDARD",
            get_parameter_value(key=ParameterKeys.INVOICE_TAX_REGIME, cache={}),
        )

    def test_section19ExemptionReason_hasADefault(self):
        self.assertEqual(
            "Steuerbefreiung für Kleinunternehmer nach § 19 UStG",
            get_parameter_value(
                key=ParameterKeys.INVOICE_SECTION_19_EXEMPTION_REASON, cache={}
            ),
        )

    def test_zeroTaxCategories_defaultIsOutOfScope(self):
        self.assertEqual(
            "O",
            get_parameter_value(
                key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
                cache={},
            ),
        )

    def test_solidarityTaxRatePercent_defaultIsSeven(self):
        self.assertEqual(
            7.0,
            get_parameter_value(
                key=ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT,
                cache={},
            ),
        )

    def test_deliveryChargeTaxCategory_defaultIsFollowProducts(self):
        self.assertEqual(
            "FOLLOW_PRODUCTS",
            get_parameter_value(
                key=ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY, cache={}
            ),
        )

    def test_deliveryChargeTaxRatePercent_defaultIsSeven(self):
        self.assertEqual(
            7.0,
            get_parameter_value(
                key=ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT, cache={}
            ),
        )

    def test_coopShareTaxCategory_isInBusinessCategoryAndDefaultsToOutOfScope(self):
        parameter = TapirParameter.objects.get(
            key=ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY
        )
        self.assertEqual(ParameterCategory.BUSINESS, parameter.category)
        self.assertEqual(
            "O",
            get_parameter_value(
                key=ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY, cache={}
            ),
        )

    def test_taxExemptionReason_hasAGenericDefault(self):
        self.assertEqual(
            "Steuerfrei nach § 4 UStG",
            get_parameter_value(
                key=ParameterKeys.INVOICE_TAX_EXEMPTION_REASON, cache={}
            ),
        )
