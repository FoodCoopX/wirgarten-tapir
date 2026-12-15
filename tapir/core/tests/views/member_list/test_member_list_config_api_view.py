import datetime

from django.urls import reverse
from rest_framework import status

from tapir.associations.tests.factories import AssociationMembershipTypeFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION, LEGAL_STATUS_COOPERATIVE
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    NOW,
    GrowingPeriodFactory,
    MemberFactory,
    PickupLocationFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestMemberListConfigApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, NOW)

    def _get_config(self) -> dict:
        response = self.client.get(reverse("core:member_list_config"))
        self.assertStatusCode(response, status.HTTP_200_OK)
        return response.json()

    def test_get_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self.client.get(reverse("core:member_list_config"))

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_cooperative_returnsCooperativeOptions(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COOPERATIVE
        )
        self._login_as_admin()
        second = PickupLocationFactory.create(name="Zentrum")
        first = PickupLocationFactory.create(name="Hof")

        config = self._get_config()

        self.assertTrue(config["is_cooperative"])
        self.assertFalse(config["is_association"])
        self.assertFalse(config["show_deposits"])
        self.assertEqual(
            [{"id": first.id, "label": "Hof"}, {"id": second.id, "label": "Zentrum"}],
            config["pickup_locations"],
        )
        self.assertEqual(
            ["mitglied", "foerdermitglied", "student", "nicht-mitglied"],
            [option["id"] for option in config["membership_types"]],
        )

    def test_get_associationWithSupportingType_supportingMemberChoiceNotOffered(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        supporting_type = AssociationMembershipTypeFactory.create(
            is_supporting_membership=True
        )
        self._login_as_admin()

        config = self._get_config()

        self.assertEqual(
            [supporting_type.id, "no_membership"],
            [option["id"] for option in config["membership_types"]],
        )

    def test_get_associationWithoutSupportingType_supportingMemberChoiceOffered(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        membership_type = AssociationMembershipTypeFactory.create(
            is_supporting_membership=False
        )
        self._login_as_admin()

        config = self._get_config()

        self.assertEqual(
            [membership_type.id, "foerdermitglied", "no_membership"],
            [option["id"] for option in config["membership_types"]],
        )

    def test_get_automaticRenewalEnabled_contractStatusFilterHidden(self):
        self._set_parameter(
            key=ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, value=True
        )
        GrowingPeriodFactory.create(start_date=datetime.date(2024, 1, 1))
        self._login_as_admin()

        config = self._get_config()

        self.assertEqual("hidden", config["contract_status_filter_state"])

    def test_get_automaticRenewalDisabledWithoutNextPeriod_contractStatusFilterDisabled(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, value=False
        )
        self._login_as_admin()

        config = self._get_config()

        self.assertEqual("disabled", config["contract_status_filter_state"])

    def test_get_automaticRenewalDisabledWithNextPeriod_contractStatusFilterEnabled(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, value=False
        )
        GrowingPeriodFactory.create(start_date=datetime.date(2024, 1, 1))
        self._login_as_admin()

        config = self._get_config()

        self.assertEqual("enabled", config["contract_status_filter_state"])
