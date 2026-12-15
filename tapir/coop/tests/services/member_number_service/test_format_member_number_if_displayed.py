import datetime
from unittest.mock import MagicMock, patch

from tapir.coop.services.member_number_service import MemberNumberService
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(MemberNumberService, "format_member_number", autospec=True)
@patch.object(MemberNumberService, "should_display_member_number", autospec=True)
class TestFormatMemberNumberIfDisplayed(TapirUnitTest):
    def test_formatMemberNumberIfDisplayed_numberShouldBeDisplayed_returnsFormattedNumber(
        self,
        mock_should_display_member_number: MagicMock,
        mock_format_member_number: MagicMock,
    ):
        member = MemberFactory.build(member_no=17)
        reference_date = datetime.date(year=2026, month=3, day=1)
        cache = {}
        mock_should_display_member_number.return_value = True
        mock_format_member_number.return_value = "BT0017"

        result = MemberNumberService.format_member_number_if_displayed(
            member=member, reference_date=reference_date, cache=cache
        )

        self.assertEqual("BT0017", result)
        mock_should_display_member_number.assert_called_once_with(
            member=member, reference_date=reference_date, cache=cache
        )
        mock_format_member_number.assert_called_once_with(member_number=17, cache=cache)

    def test_formatMemberNumberIfDisplayed_numberShouldNotBeDisplayed_returnsNone(
        self,
        mock_should_display_member_number: MagicMock,
        mock_format_member_number: MagicMock,
    ):
        mock_should_display_member_number.return_value = False

        result = MemberNumberService.format_member_number_if_displayed(
            member=MemberFactory.build(member_no=17),
            reference_date=datetime.date(year=2026, month=3, day=1),
            cache={},
        )

        self.assertIsNone(result)
        mock_format_member_number.assert_not_called()
