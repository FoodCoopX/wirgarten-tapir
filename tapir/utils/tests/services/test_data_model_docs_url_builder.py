from tapir.accounts.models import TapirUser
from tapir.log.models import LogEntry
from tapir.utils.services.data_model_docs_url_builder import DataModelDocsUrlBuilder
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestDataModelDocsUrlBuilder(TapirUnitTest):
    def test_buildAppUrl_fromAppPage_goesUpOneDirectory(self):
        self.assertEqual(
            "../log/", DataModelDocsUrlBuilder.build_app_url("log", from_app_page=True)
        )

    def test_buildAppUrl_fromIndexPage_pointsToTheSubdirectory(self):
        self.assertEqual(
            "log/", DataModelDocsUrlBuilder.build_app_url("log", from_app_page=False)
        )

    def test_buildModelUrl_modelOnTheSamePage_returnsTheAnchor(self):
        self.assertEqual(
            "#logentry",
            DataModelDocsUrlBuilder.build_model_url(LogEntry, "log", {"log"}),
        )

    def test_buildModelUrl_modelOnAnotherAppPage_returnsItsPageWithAnchor(self):
        self.assertEqual(
            "../log/#logentry",
            DataModelDocsUrlBuilder.build_model_url(
                LogEntry, "accounts", {"accounts", "log"}
            ),
        )

    def test_buildModelUrl_fromIndexPage_returnsTheAppPageWithAnchor(self):
        self.assertEqual(
            "accounts/#tapiruser",
            DataModelDocsUrlBuilder.build_model_url(TapirUser, None, {"accounts"}),
        )

    def test_buildModelUrl_appWithoutPage_returnsNone(self):
        self.assertIsNone(
            DataModelDocsUrlBuilder.build_model_url(LogEntry, "accounts", {"accounts"})
        )
