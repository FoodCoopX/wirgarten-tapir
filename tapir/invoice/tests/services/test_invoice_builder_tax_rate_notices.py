"""The tax rate fallback is reported once per batch, not once per member and period."""

from tapir.invoice.services.invoice_builder import InvoiceBuilder
from tapir.wirgarten.tests.test_utils import TapirUnitTest

LOGGER_NAME = "tapir.invoice.services.invoice_builder"


class TestTaxRateFallbackNotices(TapirUnitTest):
    def test_logTaxRateFallbackNotices_oneLinePerSourceAndProductTypeCount(self):
        cache = {}
        for _ in range(2):
            InvoiceBuilder._add_tax_rate_fallback_notice(
                cache=cache,
                source="payment_type_solidarity_contribution",
                product_type_count=2,
            )
        InvoiceBuilder._add_tax_rate_fallback_notice(
            cache=cache, source="", product_type_count=0
        )

        with self.assertLogs(LOGGER_NAME, level="WARNING") as log_records:
            InvoiceBuilder._log_tax_rate_fallback_notices(cache=cache)

        self.assertEqual(2, len(log_records.records))
        output = "\n".join(log_records.output)
        self.assertIn("2 positions", output)
        self.assertIn("payment_type_solidarity_contribution", output)
        self.assertIn("(0 product types)", output)
        self.assertEqual({}, cache)

    def test_logTaxRateFallbackNotices_withoutNotices_logsNothing(self):
        with self.assertNoLogs(LOGGER_NAME, level="WARNING"):
            InvoiceBuilder._log_tax_rate_fallback_notices(cache={})
