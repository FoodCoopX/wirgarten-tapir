from unittest.mock import patch, Mock, ANY

from tapir.payments.services.credit_payout_repair_service import (
    CreditPayoutRepairService,
)
from tapir.payments.tasks import repair_missing_credit_payouts
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestRepairMissingCreditPayouts(TapirUnitTest):
    @patch.object(CreditPayoutRepairService, "repair_missing_payouts", autospec=True)
    def test_repairMissingCreditPayouts_default_callsServiceWithoutDryRun(
        self, mock_repair_missing_payouts: Mock
    ):
        repair_missing_credit_payouts()

        mock_repair_missing_payouts.assert_called_once_with(dry_run=False, cache=ANY)
