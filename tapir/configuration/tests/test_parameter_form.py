from django.test import override_settings

from tapir.configuration.forms import ParameterForm
from tapir.wirgarten.constants import ParameterCategory
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestParameterForm(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    @override_settings(BAKERY_ENABLED=False)
    def test_init_bakeryDisabled_bakeryCategoryIsHidden(self):
        form = ParameterForm()

        self.assertNotIn(ParameterCategory.BAKERY, form.categories)
        self.assertNotIn(ParameterKeys.BAKERY_STOVE_LAYERS, form.fields)

    @override_settings(BAKERY_ENABLED=True)
    def test_init_bakeryEnabled_bakeryCategoryIsShown(self):
        form = ParameterForm()

        self.assertIn(ParameterCategory.BAKERY, form.categories)
        self.assertIn(ParameterKeys.BAKERY_STOVE_LAYERS, form.fields)

    @override_settings(BIDDING_ROUND_FEATURE_ENABLED=False)
    def test_init_biddingRoundFeatureSettingOff_biddingRoundCategoryIsHidden(self):
        form = ParameterForm()

        self.assertNotIn(ParameterCategory.BIDDING_ROUND, form.categories)
        self.assertNotIn(ParameterKeys.BIDDING_ROUND_ENABLED, form.fields)

    @override_settings(BIDDING_ROUND_FEATURE_ENABLED=True)
    def test_init_biddingRoundFeatureSettingOn_enabledParameterIsShown(self):
        form = ParameterForm()

        self.assertIn(ParameterCategory.BIDDING_ROUND, form.categories)
        self.assertIn(ParameterKeys.BIDDING_ROUND_ENABLED, form.fields)

    @override_settings(INVOICE_MODULE_ENABLED=False)
    def test_init_invoiceModuleDisabled_invoiceCategoryIsHidden(self):
        form = ParameterForm()

        self.assertNotIn(ParameterCategory.INVOICE, form.categories)
        self.assertNotIn(ParameterKeys.INVOICE_ENABLED, form.fields)
        self.assertNotIn(ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY, form.fields)
        self.assertNotIn(ParameterKeys.PAYMENT_ORGANISATION_BANK_NAME, form.fields)

    @override_settings(INVOICE_MODULE_ENABLED=True)
    def test_init_invoiceModuleEnabled_invoiceCategoryIsShown(self):
        form = ParameterForm()

        self.assertIn(ParameterCategory.INVOICE, form.categories)
        self.assertIn(ParameterKeys.INVOICE_ENABLED, form.fields)

    @override_settings(INVOICE_MODULE_ENABLED=True)
    def test_init_invoicingDisabled_onlyTheInvoicingSwitchIsShown(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

        form = ParameterForm()

        self.assertIn(ParameterKeys.INVOICE_ENABLED, form.fields)
        for key in [
            ParameterKeys.INVOICE_MAIL_SEND_ENABLED,
            ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY,
            ParameterKeys.PAYMENT_ORGANISATION_BANK_NAME,
        ]:
            with self.subTest(key=key):
                self.assertNotIn(key, form.fields)

    @override_settings(INVOICE_MODULE_ENABLED=True)
    def test_init_invoicingEnabled_invoiceParametersAreShown(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)

        form = ParameterForm()

        for key in [
            ParameterKeys.INVOICE_ENABLED,
            ParameterKeys.INVOICE_MAIL_SEND_ENABLED,
            ParameterKeys.INVOICE_COOP_SHARES_TAX_CATEGORY,
            ParameterKeys.PAYMENT_ORGANISATION_BANK_NAME,
        ]:
            with self.subTest(key=key):
                self.assertIn(key, form.fields)

    def test_isValid_stringValueLongerThanDatabaseColumn_fieldHasError(self):
        form = ParameterForm(data={ParameterKeys.SITE_NAME: "a" * 4097})

        self.assertFalse(form.is_valid())
        self.assertIn(ParameterKeys.SITE_NAME, form.errors)

    def test_isValid_solidarityTaxProductTypeEmpty_theEmptyOptionIsAccepted(self):
        # "Kein fester Produkttyp" is the empty option of the product type dropdown. Without the
        # empty option being allowed, saving the form failed even though the option was offered.
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)
        form = ParameterForm(
            data={ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_TAX_PRODUCT_TYPE: ""}
        )

        self.assertNotIn(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_TAX_PRODUCT_TYPE, form.errors
        )

    def test_clean_stringValueWithCarriageReturns_carriageReturnsReplacedByNewlines(
        self,
    ):
        form = ParameterForm(data={ParameterKeys.SITE_NAME: "a\r\nb\rc\nd"})
        form.is_valid()

        self.assertEqual(
            "a\nb\nc\nd",
            form.cleaned_data[ParameterKeys.SITE_NAME],
        )

    def test_init_biddingRoundBidSwitches_showCapacityWarning(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        form = ParameterForm()

        for key in [
            ParameterKeys.BIDDING_ROUND_BID_SHARES_ENABLED,
            ParameterKeys.BIDDING_ROUND_BID_CAROUSEL_ENABLED,
        ]:
            with self.subTest(key=key):
                self.assertIn("alert alert-warning", form.fields[key].help_text)
                self.assertIn("Kapazitätsprüfung", form.fields[key].help_text)

    def test_init_deliveryChargeCategoryFollowProducts_rateIsHidden(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)
        self._set_parameter(
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY, "FOLLOW_PRODUCTS"
        )

        form = ParameterForm()

        self.assertNotIn(
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT, form.fields
        )

    def test_init_deliveryChargeCategoryTaxRate_rateIsShown(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)
        self._set_parameter(
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_CATEGORY, "TAX_RATE"
        )

        form = ParameterForm()

        self.assertIn(
            ParameterKeys.INVOICE_DELIVERY_CHARGE_TAX_RATE_PERCENT, form.fields
        )

    def test_init_solidarityCategoryOutOfScope_rateIsHidden(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)
        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            "O",
        )

        form = ParameterForm()

        self.assertNotIn(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT,
            form.fields,
        )

    def test_init_solidarityCategoryTaxRate_rateIsShown(self):
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)
        self._set_parameter(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_CATEGORY,
            "S",
        )

        form = ParameterForm()

        self.assertIn(
            ParameterKeys.INVOICE_SOLIDARITY_CONTRIBUTION_WITHOUT_PRODUCT_TAX_RATE_PERCENT,
            form.fields,
        )
