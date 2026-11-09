from tapir.invoice.services.member_invoice_overview_service import (
    MemberInvoiceOverviewService,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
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
