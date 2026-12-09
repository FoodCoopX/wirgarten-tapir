from tapir.accounts.models import TapirUser
from tapir.log.models import LogEntry
from tapir.utils.services.data_model_introspector import DataModelIntrospector
from tapir.wirgarten.models import Member
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestDataModelIntrospector(TapirUnitTest):
    def test_getIncomingRelations_default_returnsTheModelsThatReferenceThisModel(self):
        relations = DataModelIntrospector.get_incoming_relations(TapirUser)

        self.assertIn((LogEntry, LogEntry._meta.get_field("user")), relations)
        self.assertIn((Member, Member._meta.get_field("tapiruser_ptr")), relations)

    def test_getIncomingRelations_relatedNameHidden_returnsTheRelationAnyway(self):
        relations = DataModelIntrospector.get_incoming_relations(TapirUser)

        self.assertIn((LogEntry, LogEntry._meta.get_field("actor")), relations)

    def test_getIncomingRelations_manyToManyField_ignoresTheThroughTable(self):
        relations = DataModelIntrospector.get_incoming_relations(TapirUser)

        self.assertFalse(
            any(source._meta.auto_created for source, _ in relations),
        )

    def test_getIncomingRelations_relationToTheParentModel_ignoresTheRelation(self):
        relations = DataModelIntrospector.get_incoming_relations(Member)

        self.assertNotIn(LogEntry, [source for source, _ in relations])
