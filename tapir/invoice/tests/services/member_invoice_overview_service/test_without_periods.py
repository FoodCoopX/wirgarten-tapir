from unittest.mock import patch

from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import GrowingPeriodFactory, MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestMemberInvoiceOverviewServiceWithoutPeriods(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_getOverview_withoutGrowingPeriods_returnsNothing(self):
        member = MemberFactory.create()

        overview = MemberInvoiceOverviewService.get_overview(member=member, cache={})

        self.assertEqual(
            {"current_period": None, "next_period": None, "past_periods": []}, overview
        )

    @patch.object(TapirCache, "get_all_growing_periods_ascending")
    @patch.object(TapirCache, "get_growing_period_at_date")
    def test_getCurrentAndNextGrowingPeriods_currentPeriodNotInList_returnsEmptyList(
        self,
        mock_get_growing_period_at_date,
        mock_get_all_growing_periods_ascending,
    ):
        mock_get_all_growing_periods_ascending.return_value = []
        mock_get_growing_period_at_date.return_value = GrowingPeriodFactory.build()

        periods = MemberInvoiceOverviewService.get_current_and_next_growing_periods(
            cache={}
        )

        self.assertEqual([], periods)
