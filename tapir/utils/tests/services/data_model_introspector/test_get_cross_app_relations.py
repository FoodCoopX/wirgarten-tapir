from django.apps import apps

from tapir.log.models import LogEntry
from tapir.utils.services.data_model_introspector import DataModelIntrospector
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestDataModelIntrospector(TapirUnitTest):
    def test_getCrossAppRelations_default_returnsOnlyRelationsBetweenTheGivenApps(
        self,
    ):
        relations = DataModelIntrospector.get_cross_app_relations(
            [apps.get_app_config(label) for label in ["accounts", "log"]]
        )

        self.assertIn(
            (LogEntry, LogEntry._meta.get_field("user")),
            relations,
        )
        self.assertTrue(
            all(model._meta.app_label != "wirgarten" for model, _ in relations)
        )

    def test_getCrossAppRelations_targetAppNotGiven_ignoresTheRelation(self):
        relations = DataModelIntrospector.get_cross_app_relations(
            [apps.get_app_config("log")]
        )

        self.assertEqual([], relations)
