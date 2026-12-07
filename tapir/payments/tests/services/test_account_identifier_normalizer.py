from tapir.payments.services.account_identifier_normalizer import (
    AccountIdentifierNormalizer,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestAccountIdentifierNormalizer(TapirUnitTest):
    def test_normalize_spacesHyphensAndLowercase_removedAndUppercased(self):
        self.assertEqual(
            "DE89370400440532013000",
            AccountIdentifierNormalizer.normalize(" de89 3704-0044\t0532 0130 00 "),
        )

    def test_normalize_alreadyNormalized_unchanged(self):
        self.assertEqual(
            "TESTBIC1234", AccountIdentifierNormalizer.normalize("TESTBIC1234")
        )
