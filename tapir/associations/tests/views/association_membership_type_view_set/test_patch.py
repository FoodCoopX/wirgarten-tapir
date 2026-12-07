import json

from django.urls import reverse
from rest_framework import status

from tapir.associations.services.association_membership_type_availability_validator import (
    AssociationMembershipTypeAvailabilityValidator,
)
from tapir.associations.tests.factories import AssociationMembershipTypeFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestAssociationMembershipTypeViewSetPatch(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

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
