from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.bidding_round.tests.helpers import create_open_round
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(BIDDING_ROUND_FEATURE_ENABLED=True)
class TestBiddingRoundFeatureFlagGating(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.client.force_login(MemberFactory.create(is_superuser=True))

    def test_masterFlagOff_adminEndpoint_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, False)

        response = self.client.get(reverse("bidding_rounds:round_list_create"))

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    @override_settings(BIDDING_ROUND_FEATURE_ENABLED=False)
    def test_featureSettingOff_adminEndpoint_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)

        response = self.client.get(reverse("bidding_rounds:round_list_create"))

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    @override_settings(BIDDING_ROUND_FEATURE_ENABLED=False)
    def test_featureSettingOff_publicData_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_masterFlagOn_adminEndpoint_reachable(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)

        response = self.client.get(reverse("bidding_rounds:round_list_create"))

        self.assertStatusCode(response, status.HTTP_200_OK)

    def test_masterFlagOff_publicData_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, False)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_urlFlagOff_publicData_authenticated_reachable(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, False)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertFalse(response.data["url_enabled"])

    def test_urlFlagOff_publicData_anonymous_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, False)
        self.client.logout()

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_urlFlagOff_adminEndpoint_staysReachable(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, False)

        response = self.client.get(reverse("bidding_rounds:round_list_create"))

        self.assertStatusCode(response, status.HTTP_200_OK)

    def test_urlFlagOff_publicResults_authenticated_reachable(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, False)
        bidding_round = create_open_round()

        response = self.client.get(
            reverse("bidding_rounds:public_results", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_200_OK)

    def test_urlFlagOff_publicResults_anonymous_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, False)
        bidding_round = create_open_round()
        self.client.logout()

        response = self.client.get(
            reverse("bidding_rounds:public_results", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_urlFlagOff_memberBid_anonymous_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, False)
        bidding_round = create_open_round()
        self.client.logout()

        response = self.client.get(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_urlFlagOff_memberBid_authenticated_reachable(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, False)
        bidding_round = create_open_round()

        response = self.client.get(
            reverse("bidding_rounds:member_bid", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_200_OK)

    def test_statusFlagOff_publicResults_returns404ForMembers(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_STATUS_ENABLED, False)
        bidding_round = create_open_round()

        response = self.client.get(
            reverse("bidding_rounds:public_results", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_statusPublicFlagOff_publicResults_anonymous_returns404(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_STATUS_PUBLIC_ENABLED, False)
        bidding_round = create_open_round()
        self.client.logout()

        response = self.client.get(
            reverse("bidding_rounds:public_results", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)

    def test_statusPublicFlagOff_publicResults_membersReachable(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_STATUS_PUBLIC_ENABLED, False)
        bidding_round = create_open_round()

        response = self.client.get(
            reverse("bidding_rounds:public_results", args=[bidding_round.id])
        )

        self.assertStatusCode(response, status.HTTP_200_OK)

    def test_publicData_containsStatusFlags(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_STATUS_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_STATUS_PUBLIC_ENABLED, False)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTrue(response.data["status_enabled"])
        self.assertFalse(response.data["status_public_enabled"])
