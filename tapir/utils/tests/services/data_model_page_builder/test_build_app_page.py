from django.apps import apps

from tapir.utils.services.data_model_page_builder import DataModelPageBuilder
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestDataModelPageBuilder(TapirUnitTest):
    def build_accounts_page(self, documented_app_labels: list[str]) -> str:
        return DataModelPageBuilder.build_app_page(
            apps.get_app_config("accounts"),
            [apps.get_app_config(label) for label in documented_app_labels],
        )

    def test_buildAppPage_default_containsBothDiagramsOfTheApp(self):
        page = self.build_accounts_page(["accounts"])

        self.assertTrue(page.startswith("# accounts\n"))
        self.assertIn("## Entity relationship diagram\n\n```mermaid\nerDiagram\n", page)
        self.assertIn("## Class diagram\n\n```mermaid\nclassDiagram\n", page)
        self.assertIn("    class TapirUser {", page)
        self.assertTrue(page.endswith("\n"))
        self.assertFalse(page.endswith("\n\n"))

    def test_buildAppPage_default_linksTheOverviewAndEachModelSection(self):
        page = self.build_accounts_page(["accounts"])

        self.assertIn("[Data model overview](README.md)", page)
        self.assertIn("[TapirUser](#tapiruser)", page)
        self.assertIn("### TapirUser\n", page)

    def test_buildAppPage_otherAppsDocumented_linksTheReferencingApps(self):
        page = self.build_accounts_page(["accounts", "log", "wirgarten"])

        self.assertIn("References to:\n\n- [log](log.md): inherits 1\n", page)
        self.assertIn("- [wirgarten](wirgarten.md): inherits 1\n", page)

    def test_buildAppPage_otherAppsDocumented_linksTheModelsInBothDirections(self):
        page = self.build_accounts_page(["accounts", "log"])

        self.assertIn(
            "| logentry_ptr | [log.LogEntry](log.md#logentry) | inherits |", page
        )
        self.assertIn("| [log.LogEntry](log.md#logentry) | actor | CASCADE |", page)
        self.assertIn(
            "| [EmailChangeRequest](#emailchangerequest) | user | DO_NOTHING |", page
        )

    def test_buildAppPage_appOfTheModelNotDocumented_namesTheModelWithoutLink(self):
        page = self.build_accounts_page(["accounts"])

        self.assertIn("| log.LogEntry | user | PROTECT |", page)
        self.assertIn("No references to other apps.", page)

    def test_buildAppPage_otherAppsDocumented_linksTheClassesToTheirDocsPages(self):
        page = self.build_accounts_page(["accounts", "log"])

        self.assertIn('    click LogEntry href "../log/#logentry"', page)
        self.assertIn('    click TapirUser href "#tapiruser"', page)
