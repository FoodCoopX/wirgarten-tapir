import datetime
from unittest.mock import patch, MagicMock

from django.core.exceptions import ValidationError

from tapir.solidarity_contribution.services.solidarity_validator import (
    SolidarityValidator,
)
from tapir.subscriptions.services.tapir_order_builder import TapirOrderBuilder
from tapir.waiting_list.services.waiting_list_entry_confirmation_applier import (
    WaitingListEntryConfirmationApplier,
)
from tapir.waiting_list.services.waiting_list_entry_confirmation_validator import (
    WaitingListEntryConfirmationValidator,
)
from tapir.waiting_list.tests.factories import WaitingListEntryFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    TapirOrderBuilder,
    "build_tapir_order_from_waiting_list_entry",
    autospec=True,
    return_value={},
)
@patch.object(
    WaitingListEntryConfirmationApplier,
    "get_contract_start_date",
    autospec=True,
    return_value=datetime.date(year=2026, month=5, day=11),
)
@patch.object(
    SolidarityValidator,
    "is_the_ordered_solidarity_allowed",
    autospec=True,
    return_value=True,
)
@patch.object(
    WaitingListEntryConfirmationApplier,
    "should_ask_for_solidarity_contribution",
    autospec=True,
    return_value=True,
)
class TestValidateSolidarityContribution(TapirUnitTest):
    def test_validateSolidarityContribution_contributionNotAsked_doesntValidate(
        self,
        mock_should_ask_for_solidarity_contribution: MagicMock,
        mock_is_the_ordered_solidarity_allowed: MagicMock,
        _: MagicMock,
        __: MagicMock,
    ):
        mock_should_ask_for_solidarity_contribution.return_value = False
        mock_is_the_ordered_solidarity_allowed.return_value = False
        waiting_list_entry = WaitingListEntryFactory.build()
        cache = {}

        WaitingListEntryConfirmationValidator.validate_solidarity_contribution(
            waiting_list_entry=waiting_list_entry,
            validated_data={"solidarity_contribution": -16},
            cache=cache,
        )

        mock_should_ask_for_solidarity_contribution.assert_called_once_with(
            waiting_list_entry=waiting_list_entry, cache=cache
        )
        mock_is_the_ordered_solidarity_allowed.assert_not_called()

    def test_validateSolidarityContribution_contributionAllowed_noError(
        self,
        _: MagicMock,
        mock_is_the_ordered_solidarity_allowed: MagicMock,
        mock_get_contract_start_date: MagicMock,
        mock_build_tapir_order_from_waiting_list_entry: MagicMock,
    ):
        waiting_list_entry = WaitingListEntryFactory.build()
        cache = {}

        WaitingListEntryConfirmationValidator.validate_solidarity_contribution(
            waiting_list_entry=waiting_list_entry,
            validated_data={"solidarity_contribution": 12},
            cache=cache,
        )

        mock_get_contract_start_date.assert_called_once_with(
            waiting_list_entry=waiting_list_entry, cache=cache
        )
        mock_build_tapir_order_from_waiting_list_entry.assert_called_once_with(
            waiting_list_entry
        )
        mock_is_the_ordered_solidarity_allowed.assert_called_once_with(
            amount=12,
            start_date=datetime.date(year=2026, month=5, day=11),
            order={},
            cache=cache,
        )

    def test_validateSolidarityContribution_contributionTooLow_raisesValidationError(
        self,
        _: MagicMock,
        mock_is_the_ordered_solidarity_allowed: MagicMock,
        __: MagicMock,
        ___: MagicMock,
    ):
        mock_is_the_ordered_solidarity_allowed.return_value = False

        with self.assertRaisesMessage(ValidationError, "Solidarbeitrag zu niedrig"):
            WaitingListEntryConfirmationValidator.validate_solidarity_contribution(
                waiting_list_entry=WaitingListEntryFactory.build(),
                validated_data={"solidarity_contribution": -16},
                cache={},
            )
