from django.utils import timezone

from tapir.invoice.services.invoice_settings_validator import InvoiceSettingsValidator
from tapir.wirgarten.models import MandateReference
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestInvoiceSettingsValidator(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self._complete_settings()

    def test_getMissingZugferdSettings_completeSettings_returnsNothing(self):
        member = self._build_complete_member()

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={}, member=member
        )

        self.assertEqual([], missing)

    def test_hasZugferdSettings_completeSettings_returnsTrue(self):
        member = self._build_complete_member()

        self.assertTrue(
            InvoiceSettingsValidator.has_zugferd_settings(cache={}, member=member)
        )

    def test_getMissingZugferdSettings_missingVatId_reportsTheVatId(self):
        self._set_parameter(ParameterKeys.INVOICE_VAT_ID, "")

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={}, member=self._build_complete_member()
        )

        self.assertEqual(1, len(missing))
        self.assertIn("vat_id", missing[0])

    def test_getMissingZugferdSettings_missingVatIdAndTaxNumber_reportsTheAlternative(
        self,
    ):
        self._set_parameter(ParameterKeys.INVOICE_VAT_ID, "")
        self._set_parameter(ParameterKeys.INVOICE_TAX_NUMBER, "")

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={}, member=self._build_complete_member()
        )

        self.assertEqual(1, len(missing))
        self.assertIn("USt-IdNr. oder Steuernummer", missing[0])

    def test_getMissingZugferdSettings_outOfScopeWithTaxNumber_returnsNothing(self):
        self._set_parameter(ParameterKeys.INVOICE_VAT_ID, "")
        self._set_parameter(ParameterKeys.INVOICE_TAX_NUMBER, "123/45678")

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={},
            member=self._build_complete_member(),
            tax_categories={"O"},
        )

        self.assertEqual([], missing)

    def test_getMissingZugferdSettings_outOfScopeWithoutTaxNumber_reportsIt(self):
        self._set_parameter(ParameterKeys.INVOICE_TAX_NUMBER, "")

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={},
            member=self._build_complete_member(),
            tax_categories={"O"},
        )

        self.assertEqual(1, len(missing))
        self.assertIn("tax_number", missing[0])

    def test_getMissingZugferdSettings_missingCreditorIdentifier_reportsIt(self):
        self._set_parameter(ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER, "")

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={}, member=self._build_complete_member()
        )

        self.assertEqual(1, len(missing))
        self.assertIn("creditor_identifier", missing[0])

    def test_getMissingZugferdSettings_missingSitePostcode_reportsThePostcode(self):
        self._set_parameter(ParameterKeys.SITE_POSTCODE, "")

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={}, member=self._build_complete_member()
        )

        self.assertEqual(1, len(missing))
        self.assertIn("site.postcode", missing[0])

    def test_getMissingZugferdSettings_missingSellerEmail_reportsTheElectronicAddress(
        self,
    ):
        self._set_parameter(ParameterKeys.SITE_EMAIL, "")

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={}, member=self._build_complete_member()
        )

        self.assertEqual(1, len(missing))
        self.assertIn("site.email", missing[0])

    def test_getMissingZugferdSettings_missingContactName_reportsTheContact(self):
        self._set_parameter(ParameterKeys.SITE_ADMIN_NAME, "")

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={}, member=self._build_complete_member()
        )

        self.assertEqual(1, len(missing))
        self.assertIn("site.admin_name", missing[0])

    def test_getMissingZugferdSettings_missingMemberPostcode_reportsTheMemberAddress(
        self,
    ):
        member = self._build_complete_member(postcode="")

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={}, member=member
        )

        self.assertEqual(1, len(missing))
        self.assertIn("PLZ und Ort des Mitglieds", missing[0])

    def test_getMissingZugferdSettings_missingMandateReference_reportsIt(self):
        member = MemberFactory.create(
            member_no=4242,
            street="Beispielweg 2",
            postcode="54321",
            city="Beispieldorf",
            email="member@example.com",
        )

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(
            cache={}, member=member
        )

        self.assertEqual(1, len(missing))
        self.assertIn("SEPA-Mandatsreferenz", missing[0])

    def test_getMissingZugferdSettings_withoutMember_ignoresTheMemberSettings(self):
        member = MemberFactory.create(member_no=4243)

        missing = InvoiceSettingsValidator.get_missing_zugferd_settings(cache={})

        self.assertEqual([], missing)
        self.assertFalse(
            InvoiceSettingsValidator.has_zugferd_settings(cache={}, member=member)
        )

    def _complete_settings(self) -> None:
        self._set_parameter(ParameterKeys.INVOICE_VAT_ID, "DE123456789")
        self._set_parameter(
            ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER, "DE98ZZZ09999999999"
        )
        self._set_parameter(ParameterKeys.SITE_NAME, "WirGarten Testbetrieb")
        self._set_parameter(ParameterKeys.SITE_STREET, "Teststraße 1")
        self._set_parameter(ParameterKeys.SITE_POSTCODE, "12345")
        self._set_parameter(ParameterKeys.SITE_CITY, "Teststadt")
        self._set_parameter(ParameterKeys.SITE_EMAIL, "kontakt@example.com")
        self._set_parameter(ParameterKeys.SITE_ADMIN_NAME, "Erika Musterfrau")
        self._set_parameter(ParameterKeys.SITE_ADMIN_EMAIL, "erika@example.com")

    def _build_complete_member(self, **overrides):
        member = MemberFactory.create(
            member_no=overrides.pop("member_no", 4242),
            street=overrides.pop("street", "Beispielweg 2"),
            postcode=overrides.pop("postcode", "54321"),
            city=overrides.pop("city", "Beispieldorf"),
            email=overrides.pop("email", "member@example.com"),
            **overrides,
        )
        MandateReference.objects.create(
            ref=f"MANDATE-{member.member_no}", member=member, start_ts=timezone.now()
        )
        return member
