import json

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


class TestAssociationMembershipTypeViewSet(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_list_loggedInAsNormalUser_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.get(
            reverse("associations:association_membership_types-list")
        )

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_list_loggedInAsAdmin_returnsCorrectData(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        types = AssociationMembershipTypeFactory.create_batch(size=3)

        response = self.client.get(
            reverse("associations:association_membership_types-list")
        )

        self.assertStatusCode(response, status.HTTP_200_OK)

        response_content = response.json()
        type_ids = {membership_type.id for membership_type in types}
        self.assertEqual(
            type_ids, {membership_type["id"] for membership_type in response_content}
        )

    def test_delete_default_returnsError(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        membership_type = AssociationMembershipTypeFactory.create()

        url = reverse(
            "associations:association_membership_types-detail",
            args=[membership_type.id],
        )
        response = self.client.delete(url)

        self.assertStatusCode(response, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(1, AssociationMembershipType.objects.count())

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

    def test_patch_supportingMembershipAlreadyMarked_returns400(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        AssociationMembershipTypeFactory.create(is_supporting_membership=True)
        other_type = AssociationMembershipTypeFactory.create()

        response = self.client.patch(
            reverse(
                "associations:association_membership_types-detail",
                args=[other_type.id],
            ),
            data=json.dumps({"is_supporting_membership": True}),
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)

    def test_patch_currentSupportingMembership_keepsFlagAndSucceeds(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        membership_type = AssociationMembershipTypeFactory.create(
            is_supporting_membership=True
        )

        response = self.client.patch(
            reverse(
                "associations:association_membership_types-detail",
                args=[membership_type.id],
            ),
            data=json.dumps(
                {
                    "description_in_bestell_wizard": "Neue Beschreibung",
                    "is_supporting_membership": True,
                }
            ),
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        membership_type.refresh_from_db()
        self.assertEqual(
            "Neue Beschreibung", membership_type.description_in_bestell_wizard
        )
        self.assertTrue(membership_type.is_supporting_membership)

    def test_patch_currentSupportingMembership_toFalse_succeeds(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        membership_type = AssociationMembershipTypeFactory.create(
            is_supporting_membership=True
        )

        response = self.client.patch(
            reverse(
                "associations:association_membership_types-detail",
                args=[membership_type.id],
            ),
            data=json.dumps({"is_supporting_membership": False}),
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        membership_type.refresh_from_db()
        self.assertFalse(membership_type.is_supporting_membership)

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

    def test_patch_lastSelectableMembershipTypeToSupporting_returns400(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))
        membership_type = AssociationMembershipTypeFactory.create()

        response = self.client.patch(
            reverse(
                "associations:association_membership_types-detail",
                args=[membership_type.id],
            ),
            data=json.dumps({"is_supporting_membership": True}),
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            AssociationMembershipTypeAvailabilityValidator.ERROR_MESSAGE,
            response.json()["non_field_errors"],
        )

    def test_patch_lastSelectableMembershipTypeToHidden_returns400(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))
        membership_type = AssociationMembershipTypeFactory.create()

        response = self.client.patch(
            reverse(
                "associations:association_membership_types-detail",
                args=[membership_type.id],
            ),
            data=json.dumps({"hidden_in_bestell_wizard": True}),
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            AssociationMembershipTypeAvailabilityValidator.ERROR_MESSAGE,
            response.json()["non_field_errors"],
        )

    def test_patch_selectableMembershipTypeToHiddenWithOtherSelectable_succeeds(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))
        membership_type = AssociationMembershipTypeFactory.create()
        AssociationMembershipTypeFactory.create()

        response = self.client.patch(
            reverse(
                "associations:association_membership_types-detail",
                args=[membership_type.id],
            ),
            data=json.dumps({"hidden_in_bestell_wizard": True}),
            content_type="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        membership_type.refresh_from_db()
        self.assertTrue(membership_type.hidden_in_bestell_wizard)
