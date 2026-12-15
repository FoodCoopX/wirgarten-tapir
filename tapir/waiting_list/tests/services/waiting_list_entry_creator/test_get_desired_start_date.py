import datetime
from unittest.mock import patch, MagicMock

from tapir.bestell_wizard.services.bestell_wizard_order_validator import (
    BestellWizardOrderValidator,
)
from tapir.subscriptions.services.contract_start_date_calculator import (
    ContractStartDateCalculator,
)
from tapir.waiting_list.services import waiting_list_entry_creator
from tapir.waiting_list.services.waiting_list_entry_creator import (
    WaitingListEntryCreator,
)
from tapir.wirgarten.tests.factories import GrowingPeriodFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    waiting_list_entry_creator,
    "get_today",
    autospec=True,
    return_value=datetime.date(year=2026, month=12, day=7),
)
@patch.object(
    ContractStartDateCalculator,
    "get_next_contract_start_date_in_growing_period",
    autospec=True,
    return_value=datetime.date(year=2027, month=1, day=4),
)
@patch.object(
    BestellWizardOrderValidator, "get_and_validate_growing_period", autospec=True
)
class TestGetDesiredStartDate(TapirUnitTest):
    def test_getDesiredStartDate_growingPeriodStartsInTheFuture_returnsContractStartDateOfThatGrowingPeriod(
        self,
        mock_get_and_validate_growing_period: MagicMock,
        mock_get_next_contract_start_date_in_growing_period: MagicMock,
        _: MagicMock,
    ):
        growing_period = GrowingPeriodFactory.build(
            start_date=datetime.date(year=2027, month=1, day=1)
        )
        mock_get_and_validate_growing_period.return_value = growing_period
        cache = {}

        result = WaitingListEntryCreator.get_desired_start_date(
            growing_period_id="test_growing_period_id", cache=cache
        )

        self.assertEqual(datetime.date(year=2027, month=1, day=4), result)
        mock_get_and_validate_growing_period.assert_called_once_with(
            growing_period_id="test_growing_period_id", cache=cache
        )
        mock_get_next_contract_start_date_in_growing_period.assert_called_once_with(
            growing_period=growing_period, apply_buffer_time=True, cache=cache
        )

    def test_getDesiredStartDate_growingPeriodAlreadyStarted_returnsNone(
        self,
        mock_get_and_validate_growing_period: MagicMock,
        mock_get_next_contract_start_date_in_growing_period: MagicMock,
        _: MagicMock,
    ):
        mock_get_and_validate_growing_period.return_value = GrowingPeriodFactory.build(
            start_date=datetime.date(year=2026, month=1, day=1)
        )

        result = WaitingListEntryCreator.get_desired_start_date(
            growing_period_id="test_growing_period_id", cache={}
        )

        self.assertIsNone(result)
        mock_get_next_contract_start_date_in_growing_period.assert_not_called()
