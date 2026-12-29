import datetime
from unittest.mock import Mock, patch

from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.subscriptions.services.contract_start_date_calculator import (
    ContractStartDateCalculator,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    ProductTypeFactory,
    SubscriptionFactory,
    ProductFactory,
    ProductPriceFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestGetMemberSubscriptionDataApiView(TapirIntegrationTest):
    NEXT_CONTRACT_START_DATE = datetime.date(year=2024, month=1, day=2)

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        cls.product_types = ProductTypeFactory.create_batch(size=3)
        cls.product = ProductFactory.create(type=cls.product_types[0])
        ProductPriceFactory.create(
            product=cls.product, valid_from=datetime.date(year=2023, month=1, day=1)
        )

    def setUp(self):
        super().setUp()
        self.target_member = MemberFactory.create(is_superuser=False)

        mock_timezone(test=self, now=datetime.datetime(year=2023, month=11, day=15))
        self.subscription_current = SubscriptionFactory.create(
            member=self.target_member,
            period__start_date=datetime.date(year=2023, month=1, day=1),
            product=self.product,
        )
        self.subscription_future = SubscriptionFactory.create(
            member=self.target_member,
            period__start_date=datetime.date(year=2024, month=1, day=1),
            product=self.product,
        )
        self.subscription_past = SubscriptionFactory.create(
            member=self.target_member,
            period__start_date=datetime.date(year=2022, month=1, day=1),
            product=self.product,
        )

    def test_get_memberGetsOwnData_returnsCorrectData(self):
        self.client.force_login(self.target_member)

        self.assert_returns_correct_data()

    def test_get_adminGetsDataOfAnotherMember_returnsCorrectData(self):
        admin = MemberFactory.create(is_superuser=True)
        self.client.force_login(admin)

        self.assert_returns_correct_data()

    def test_get_memberGetsDataOfAnotherMember_returns403(self):
        logged_in_member = MemberFactory.create(is_superuser=False)
        self.client.force_login(logged_in_member)

        url = reverse("subscriptions:member_subscription_data")
        url = f"{url}?member_id={self.target_member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    @override_settings(BAKERY_ENABLED=True)
    def test_get_reducingIsEnabled_membersCanReduceSizeIsTrue(self):
        self._set_parameter(ParameterKeys.BAKERY_MEMBERS_CAN_REDUCE_BREAD_SHARES, True)
        self.client.force_login(self.target_member)

        self.assertTrue(self._get_members_can_reduce_size())

    @override_settings(BAKERY_ENABLED=True)
    def test_get_reducingIsDisabledAndLoggedInAsAdmin_membersCanReduceSizeIsFalse(
        self,
    ):
        self._set_parameter(ParameterKeys.BAKERY_MEMBERS_CAN_REDUCE_BREAD_SHARES, False)
        self.client.force_login(MemberFactory.create(is_superuser=True))

        self.assertFalse(self._get_members_can_reduce_size())

    def _get_members_can_reduce_size(self) -> bool:
        response = self.client.get(
            reverse("subscriptions:member_subscription_data")
            + f"?member_id={self.target_member.id}"
        )
        self.assertStatusCode(response, status.HTTP_200_OK)
        return response.json()["members_can_reduce_size"]

    def assert_returns_correct_data(self):
        url = reverse("subscriptions:member_subscription_data")
        url = f"{url}?member_id={self.target_member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, status.HTTP_200_OK)

        response_content = response.json()
        self.assertEqual(3, len(response_content["product_types"]))
        product_type_ids = {
            product_type["id"] for product_type in response_content["product_types"]
        }
        for product_type in self.product_types:
            self.assertIn(product_type.id, product_type_ids)

        self.assertEqual(
            f"/bestell_wizard/bestell_wizard_product_type/{self.target_member.id}/product_type_id",
            response_content["bestell_wizard_url_template"],
        )

        self.assertEqual(2, len(response_content["subscriptions"]))
        subscription_ids = {
            subscription["id"] for subscription in response_content["subscriptions"]
        }
        self.assertIn(self.subscription_current.id, subscription_ids)
        self.assertIn(self.subscription_future.id, subscription_ids)
        self.assertNotIn(self.subscription_past.id, subscription_ids)

        self.assertFalse(
            response_content["is_supporting_member_at_next_contract_start"]
        )
        self.assertIsNone(response_content["next_contract_start_date"])
        self.assertIsNone(response_content["next_non_supporting_membership_start_date"])

    @patch.object(
        ContractStartDateCalculator, "get_next_contract_start_date", autospec=True
    )
    def test_get_associationAndSupportingMemberWithoutFutureChange_returnsSupportingMembershipData(
        self, mock_get_next_contract_start_date: Mock
    ):
        mock_get_next_contract_start_date.return_value = self.NEXT_CONTRACT_START_DATE
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self.client.force_login(self.target_member)
        AssociationMembershipFactory.create(
            member=self.target_member,
            type__is_supporting_membership=True,
            start_date=self.NEXT_CONTRACT_START_DATE - datetime.timedelta(days=1),
            end_date=None,
        )

        response = self.client.get(
            reverse("subscriptions:member_subscription_data")
            + f"?member_id={self.target_member.id}"
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        response_content = response.json()
        self.assertTrue(response_content["is_supporting_member_at_next_contract_start"])
        self.assertEqual(
            self.NEXT_CONTRACT_START_DATE.isoformat(),
            response_content["next_contract_start_date"],
        )
        self.assertIsNone(response_content["next_non_supporting_membership_start_date"])

    @patch.object(
        ContractStartDateCalculator, "get_next_contract_start_date", autospec=True
    )
    def test_get_associationAndFutureNonSupportingMembership_returnsItsStartDate(
        self, mock_get_next_contract_start_date: Mock
    ):
        mock_get_next_contract_start_date.return_value = self.NEXT_CONTRACT_START_DATE
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self.client.force_login(self.target_member)
        future_start_date = self.NEXT_CONTRACT_START_DATE + datetime.timedelta(days=10)
        AssociationMembershipFactory.create(
            member=self.target_member,
            type__is_supporting_membership=True,
            start_date=self.NEXT_CONTRACT_START_DATE - datetime.timedelta(days=1),
            end_date=future_start_date - datetime.timedelta(days=1),
        )
        AssociationMembershipFactory.create(
            member=self.target_member,
            type__is_supporting_membership=False,
            start_date=future_start_date,
            end_date=None,
        )

        response = self.client.get(
            reverse("subscriptions:member_subscription_data")
            + f"?member_id={self.target_member.id}"
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        response_content = response.json()
        self.assertTrue(response_content["is_supporting_member_at_next_contract_start"])
        self.assertEqual(
            future_start_date.isoformat(),
            response_content["next_non_supporting_membership_start_date"],
        )

    @patch.object(
        ContractStartDateCalculator, "get_next_contract_start_date", autospec=True
    )
    def test_get_associationAndChangeEffectiveAtNextContractStart_returnsFalse(
        self, mock_get_next_contract_start_date: Mock
    ):
        mock_get_next_contract_start_date.return_value = self.NEXT_CONTRACT_START_DATE
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self.client.force_login(self.target_member)
        AssociationMembershipFactory.create(
            member=self.target_member,
            type__is_supporting_membership=True,
            start_date=self.NEXT_CONTRACT_START_DATE - datetime.timedelta(days=10),
            end_date=self.NEXT_CONTRACT_START_DATE - datetime.timedelta(days=1),
        )
        AssociationMembershipFactory.create(
            member=self.target_member,
            type__is_supporting_membership=False,
            start_date=self.NEXT_CONTRACT_START_DATE,
            end_date=None,
        )

        response = self.client.get(
            reverse("subscriptions:member_subscription_data")
            + f"?member_id={self.target_member.id}"
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        response_content = response.json()
        self.assertFalse(
            response_content["is_supporting_member_at_next_contract_start"]
        )
        self.assertIsNone(response_content["next_non_supporting_membership_start_date"])
