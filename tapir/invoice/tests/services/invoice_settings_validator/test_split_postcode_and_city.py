from tapir.invoice.services.invoice_settings_validator import split_postcode_and_city
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestSplitPostcodeAndCity(TapirUnitTest):
    def test_splitPostcodeAndCity_leadingPostcode_isSeparated(self):
        self.assertEqual(
            ("21339", "Lüneburg"), split_postcode_and_city("21339 Lüneburg")
        )

    def test_splitPostcodeAndCity_multiWordCity_keepsTheRest(self):
        self.assertEqual(
            ("12345", "Bad Bevensen"), split_postcode_and_city("12345 Bad Bevensen")
        )

    def test_splitPostcodeAndCity_noLeadingDigits_returnsEmptyPostcode(self):
        self.assertEqual(("", "Lüneburg"), split_postcode_and_city("Lüneburg"))

    def test_splitPostcodeAndCity_emptyValue_returnsTwoEmptyStrings(self):
        self.assertEqual(("", ""), split_postcode_and_city(""))
