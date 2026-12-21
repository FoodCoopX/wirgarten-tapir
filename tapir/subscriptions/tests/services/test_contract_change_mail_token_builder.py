import datetime

from tapir.subscriptions.services.contract_change_mail_token_builder import (
    ContractChangeMailTokenBuilder,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestContractChangeMailTokenBuilder(TapirUnitTest):
    def test_formatChangeValidFrom_default_returnsCalendarWeekAndDate(self):
        self.assertEqual(
            "KW 24 (10.06.2030)",
            ContractChangeMailTokenBuilder.format_change_valid_from(
                datetime.date(year=2030, month=6, day=10)
            ),
        )

    def test_formatChangeValidFrom_dateInTheLastCalendarWeekOfThePreviousYear_returnsThatCalendarWeek(
        self,
    ):
        self.assertEqual(
            "KW 53 (01.01.2027)",
            ContractChangeMailTokenBuilder.format_change_valid_from(
                datetime.date(year=2027, month=1, day=1)
            ),
        )
