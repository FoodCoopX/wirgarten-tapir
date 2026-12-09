from django.apps import apps

from tapir.utils.services.data_model_introspector import DataModelIntrospector
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestDataModelIntrospector(TapirUnitTest):
    def test_countCrossAppRelations_default_countsTheRelationsPerAppPairByKind(self):
        counts = DataModelIntrospector.count_cross_app_relations(
            [apps.get_app_config(label) for label in ["accounts", "log"]]
        )

        self.assertEqual({"CASCADE": 1, "PROTECT": 1}, counts[("log", "accounts")])
        self.assertEqual({"inherits": 1}, counts[("accounts", "log")])
