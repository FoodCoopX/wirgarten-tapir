import datetime

from tapir.generic_exports.models import AutomatedExportCycle, CsvExport
from tapir.generic_exports.services.csv_templates.template_coop_share_cancellations import (
    TemplateCoopShareCancellations,
)
from tapir.generic_exports.exceptions import TemplateAlreadyExistsException
from tapir.generic_exports.services.member_column_provider import MemberColumnProvider
from tapir.generic_exports.services.member_segment_provider import MemberSegmentProvider
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestTemplateCoopShareCancellations(TapirIntegrationTest):
    def test_createExports_default_createsYearlyExportOnFirstOfJanuary(self):
        TemplateCoopShareCancellations.create_exports()

        export = CsvExport.objects.get()
        self.assertEqual(
            MemberSegmentProvider.SEGMENT_ID_WITH_CANCELLED_SHARES_IN_PREVIOUS_YEAR,
            export.export_segment_id,
        )
        self.assertEqual(AutomatedExportCycle.YEARLY, export.automated_export_cycle)
        self.assertEqual(1, export.automated_export_day)
        self.assertEqual(datetime.time(hour=9), export.automated_export_hour)
        self.assertEqual(
            [
                MemberColumnProvider.COLUMN_ID_MEMBER_NUMBER,
                MemberColumnProvider.COLUMN_ID_LAST_NAME,
                MemberColumnProvider.COLUMN_ID_FIRST_NAME,
                MemberColumnProvider.COLUMN_ID_FULL_ADDRESS,
                MemberColumnProvider.COLUMN_ID_EMAIL_ADDRESS,
                MemberColumnProvider.COLUMN_ID_SHARE_QUANTITY_CANCELLED_IN_PREVIOUS_YEAR,
                MemberColumnProvider.COLUMN_ID_SHARE_VALUE_CANCELLED_IN_PREVIOUS_YEAR,
                MemberColumnProvider.COLUMN_ID_SHARE_QUANTITY,
                MemberColumnProvider.COLUMN_ID_TERMINATION_DATE,
                MemberColumnProvider.COLUMN_ID_ACCOUNT_OWNER,
                MemberColumnProvider.COLUMN_ID_IBAN,
            ],
            export.column_ids,
        )
        self.assertEqual(len(export.column_ids), len(export.custom_column_names))

    def test_createExports_exportAlreadyExists_raisesException(self):
        TemplateCoopShareCancellations.create_exports()

        with self.assertRaises(TemplateAlreadyExistsException):
            TemplateCoopShareCancellations.create_exports()

        self.assertEqual(1, CsvExport.objects.count())
