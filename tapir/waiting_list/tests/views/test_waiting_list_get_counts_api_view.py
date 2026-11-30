import datetime

from django.urls import reverse

from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.waiting_list.tests.factories import WaitingListEntryFactory
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestWaitingListGetCountsApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_get_association_countsMembershipsConsistentlyWithFilters(self):
        self._login_as_admin()
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        first_membership = AssociationMembershipFactory.create(
            start_date=datetime.date(2021, 3, 1), end_date=datetime.date(2022, 2, 28)
        )
        AssociationMembershipFactory.create(
            member=first_membership.member, start_date=datetime.date(2024, 3, 1)
        )
        WaitingListEntryFactory.create(member=first_membership.member)
        WaitingListEntryFactory.create(member=MemberFactory.create())
        WaitingListEntryFactory.create()

        response = self.client.get(reverse("waiting_list:counts"))

        self.assertStatusCode(response, 200)
        self.assertEqual(
            {"all": 3, "new_members": 2, "existing_members": 1}, response.json()
        )
