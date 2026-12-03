import datetime

from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.utils.services.member_importer import MemberImporter
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestCreateSolidarityContribution(TapirIntegrationTest):
    def test_createSolidarityContribution_default_setsCreatedAtToStartDate(self):
        member = MemberFactory.create()

        MemberImporter.create_solidarity_contribution(
            member=member,
            row={
                "Solidarpreis Start_Date": "2026-03-01",
                "Solidarpreis End_Date": "2026-12-31",
            },
            target_amount=11.0,
        )

        contribution = SolidarityContribution.objects.get(member=member)
        self.assertEqual(
            datetime.date(year=2026, month=3, day=1), contribution.start_date
        )
        self.assertEqual(
            datetime.date(year=2026, month=3, day=1), contribution.created_at.date()
        )
