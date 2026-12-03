from django.urls import reverse
from rest_framework import status

from tapir.associations.models import AssociationMembershipType
from tapir.associations.services.association_membership_type_availability_validator import (
    AssociationMembershipTypeAvailabilityValidator,
)
from tapir.associations.tests.factories import AssociationMembershipTypeFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestAssociationMembershipTypeViewSetCreate(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_create_default_storesSupportingMembershipFlag(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("associations:association_membership_types-list"),
            data={
                "name": "Fördermitglied",
                "description_in_bestell_wizard": "Beschreibung",
                "order_in_bestell_wizard": 1,
                "is_supporting_membership": True,
            },
        )

        self.assertStatusCode(response, status.HTTP_201_CREATED)
        membership_type = AssociationMembershipType.objects.get(name="Fördermitglied")
        self.assertTrue(membership_type.is_supporting_membership)

    def test_create_supportingMembershipAlreadyMarked_returns400(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        AssociationMembershipTypeFactory.create(is_supporting_membership=True)

        response = self.client.post(
            reverse("associations:association_membership_types-list"),
            data={
                "name": "Neues Fördermitglied",
                "description_in_bestell_wizard": "Beschreibung",
                "order_in_bestell_wizard": 2,
                "is_supporting_membership": True,
            },
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertIn("is_supporting_membership", response.json())

    def test_create_supportingMembershipAlreadyMarkedButDeleted_succeeds(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        AssociationMembershipTypeFactory.create(
            is_supporting_membership=True, deleted=True
        )

        response = self.client.post(
            reverse("associations:association_membership_types-list"),
            data={
                "name": "Neues Fördermitglied",
                "description_in_bestell_wizard": "Beschreibung",
                "order_in_bestell_wizard": 2,
                "is_supporting_membership": True,
            },
        )

        self.assertStatusCode(response, status.HTTP_201_CREATED)

    def test_create_wouldLeaveNoSelectableMembershipType_returns400(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.post(
            reverse("associations:association_membership_types-list"),
            data={
                "name": "Fördermitglied",
                "description_in_bestell_wizard": "Beschreibung",
                "order_in_bestell_wizard": 1,
                "is_supporting_membership": True,
            },
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            AssociationMembershipTypeAvailabilityValidator.ERROR_MESSAGE,
            response.json()["non_field_errors"],
        )

    def test_create_supportingMembershipWithSelectableTypeExists_succeeds(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))
        AssociationMembershipTypeFactory.create()

        response = self.client.post(
            reverse("associations:association_membership_types-list"),
            data={
                "name": "Fördermitglied",
                "description_in_bestell_wizard": "Beschreibung",
                "order_in_bestell_wizard": 2,
                "is_supporting_membership": True,
            },
        )

        self.assertStatusCode(response, status.HTTP_201_CREATED)
