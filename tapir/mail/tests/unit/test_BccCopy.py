from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.test import override_settings

from tapir.mail.services.bcc_copy import BccCopy
from tapir.mail.services.email import build_email
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@override_settings(EMAIL_AUTO_BCC=None, EMAIL_REPLY_TO="reply@example.com")
class TestBccCopy(TapirUnitTest):
    HTML = "<html><body>Copy content</body></html>"

    def test_build_providerGivesAddress_copyGoesToProvidedAddress(self):
        copy = BccCopy.build(
            original=self._build_original(),
            html=self.HTML,
            bcc_provider=lambda: "bcc@example.com",
        )

        self.assertEqual(["bcc@example.com"], copy.to)
        self.assertEqual([], copy.bcc)

    @override_settings(EMAIL_AUTO_BCC="auto_bcc@example.com")
    def test_build_autoBccAndProviderGiveAddresses_copyGoesToBothAddresses(self):
        copy = BccCopy.build(
            original=self._build_original(),
            html=self.HTML,
            bcc_provider=lambda: "bcc@example.com",
        )

        self.assertEqual(["auto_bcc@example.com", "bcc@example.com"], copy.to)

    @override_settings(EMAIL_AUTO_BCC="auto_bcc@example.com")
    def test_build_autoBccAndNoProvider_copyGoesToAutoBccAddress(self):
        copy = BccCopy.build(
            original=self._build_original(), html=self.HTML, bcc_provider=None
        )

        self.assertEqual(["auto_bcc@example.com"], copy.to)

    def test_build_noAutoBccAndNoProvider_returnsNone(self):
        copy = BccCopy.build(
            original=self._build_original(), html=self.HTML, bcc_provider=None
        )

        self.assertIsNone(copy)

    def test_build_providerGivesEmptyValue_returnsNone(self):
        copy = BccCopy.build(
            original=self._build_original(), html=self.HTML, bcc_provider=lambda: ""
        )

        self.assertIsNone(copy)

    @override_settings(EMAIL_AUTO_BCC="")
    def test_build_autoBccIsEmpty_returnsNone(self):
        copy = BccCopy.build(
            original=self._build_original(), html=self.HTML, bcc_provider=None
        )

        self.assertIsNone(copy)

    def test_build_default_copyTakesContentAndHeadersFromOriginal(self):
        original = self._build_original()

        copy = BccCopy.build(
            original=original, html=self.HTML, bcc_provider=lambda: "bcc@example.com"
        )

        self.assertEqual(original.subject, copy.subject)
        self.assertEqual(self.HTML, copy.body)
        self.assertEqual("html", copy.content_subtype)
        self.assertEqual(["reply@example.com"], copy.reply_to)
        message = copy.message()
        self.assertEqual(original.message()["From"], message["From"])
        self.assertEqual("member@example.com", message["To"])

    def test_build_default_copyIsSentFromBounceAddressWithoutDispatchId(self):
        copy = BccCopy.build(
            original=self._build_original(),
            html=self.HTML,
            bcc_provider=lambda: "bcc@example.com",
        )

        self.assertEqual(settings.EMAIL_BOUNCE_ADDRESS, copy.from_email)

    @classmethod
    def _build_original(cls) -> EmailMultiAlternatives:
        return build_email(
            html=cls.HTML,
            subject="Test subject",
            recipients=["member@example.com"],
            tracking_url="https://example.com/tracking",
            tracking_id="dispatch_id",
        )
