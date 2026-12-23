import csv
import datetime
import io
from decimal import Decimal
from unittest.mock import patch

from tapir.payments.services.payment_export_builder import PaymentExportBuilder
from tapir.payments.services.payment_export_intended_use_builder import (
    PaymentExportIntendedUseBuilder,
)
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestBuildCsvString(TapirUnitTest):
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
            key=ParameterKeys.PAYMENT_CREDITOR_IDENTIFIER,
            value="DE98ZZZ09999999999",
        )

    @patch.object(
        PaymentExportIntendedUseBuilder,
        "build_intended_use",
        autospec=True,
        return_value="Test intended use",
    )
    def test_buildCsvString_sepaConsentBeforeMidnightUtc_mandateDateIsLocalSepaConsentDate(
        self, *_
    ):
        payment = PaymentFactory.build(
            amount=Decimal("75.20"),
            mandate_ref__start_ts=datetime.datetime(
                year=2026, month=9, day=29, tzinfo=datetime.UTC
            ),
            mandate_ref__member__sepa_consent=datetime.datetime(
                year=2026, month=2, day=28, hour=23, tzinfo=datetime.UTC
            ),
        )

        csv_string = PaymentExportBuilder.build_csv_string(
            payments=[payment], is_contract_payments=True, cache=self.cache
        )

        rows = list(
            csv.DictReader(io.StringIO(csv_string.split("\n", 2)[2]), delimiter=";")
        )
        self.assertEqual("01.03.2026", rows[0][PaymentExportBuilder.KEY_MANDATE_DATE])
