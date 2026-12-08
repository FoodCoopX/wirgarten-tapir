from tapir.utils.services.data_model_introspector import DataModelIntrospector
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestDataModelIntrospector(TapirUnitTest):
    def test_getAppConfigs_noAppLabels_returnsTheTapirAppsWithModelsSortedByLabel(
        self,
    ):
        labels = [
            app_config.label for app_config in DataModelIntrospector.get_app_configs([])
        ]

        self.assertIn("wirgarten", labels)
        self.assertIn("accounts", labels)
        self.assertNotIn("products", labels)
        self.assertNotIn("auth", labels)
        self.assertEqual(sorted(labels), labels)

    def test_getAppConfigs_appLabelsGiven_returnsTheseAppsInTheGivenOrder(self):
        labels = [
            app_config.label
            for app_config in DataModelIntrospector.get_app_configs(
                ["wirgarten", "accounts"]
            )
        ]

        self.assertEqual(["wirgarten", "accounts"], labels)
