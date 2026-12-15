from django.apps import apps

from tapir.utils.services.data_model_introspector import DataModelIntrospector
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestDataModelIntrospector(TapirUnitTest):
    def test_countTimestampFields_default_countsTheModelsPerTriggerAndFieldName(self):
        counts = DataModelIntrospector.count_timestamp_fields(
            [apps.get_app_config(label) for label in ["accounts", "log"]]
        )

        self.assertEqual({"created_at": 1, "created_date": 1}, counts["auto_now_add"])
