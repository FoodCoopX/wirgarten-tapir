import datetime
from decimal import Decimal
from unittest.mock import ANY, patch

from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tapir.associations.tests.factories import (
    AssociationMembershipFactory,
    AssociationMembershipTypeFactory,
    AssociationMembershipTypePriceFactory,
)
from tapir.bidding_round.services.bidding_round_delivery_charge_service import (
    BiddingRoundDeliveryChargeService,
)
from tapir.bidding_round.tests.helpers import create_open_round, get_product_for_round
from tapir.payments.models import MemberPaymentRhythm
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    MemberPickupLocationFactory,
    PickupLocationFactory,
    ProductFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(BIDDING_ROUND_FEATURE_ENABLED=True)
class TestPublicDataView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        self._set_parameter(ParameterKeys.BIDDING_ROUND_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_URL_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_BID_SHARES_ENABLED, True)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_BID_CAROUSEL_ENABLED, True)

    def test_get_noActiveRound_reportsEnded(self):
        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual("ended", response.data["round_status"])
        self.assertIsNone(response.data["round"])

    def test_get_productWithoutPrice_hidesTheProduct(self):
        bidding_round = create_open_round()
        ProductFactory.create(type=bidding_round.product_type)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(1, len(response.data["biddable_product"]["products"]))

    def test_get_withBidSwitches_returnsTheirValues(self):
        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTrue(response.data["bid_options"]["quantity_enabled"])
        self.assertTrue(response.data["bid_options"]["carousel_enabled"])

        self._set_parameter(ParameterKeys.BIDDING_ROUND_BID_SHARES_ENABLED, False)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_BID_CAROUSEL_ENABLED, False)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertFalse(response.data["bid_options"]["quantity_enabled"])
        self.assertFalse(response.data["bid_options"]["carousel_enabled"])

    def test_get_withMemberPickupLocation_returnsLocationAndCharge(self):
        bidding_round = create_open_round()
        member = MemberFactory.create()
        pickup_location = PickupLocationFactory.create(name="Testhof")
        MemberPickupLocationFactory.create(
            member=member,
            pickup_location=pickup_location,
            valid_from=bidding_round.growing_period.start_date
            - datetime.timedelta(days=1),
        )
        self.client.force_login(member)

        with patch.object(
            BiddingRoundDeliveryChargeService,
            "get_yearly_delivery_charge",
            return_value=Decimal("12.00"),
        ) as mock_charge:
            response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        location = response.data["current_pickup_location"]
        self.assertEqual("Testhof", location["name"])
        self.assertEqual("12.00", location["yearly_delivery_charge"])
        mock_charge.assert_called_once_with(
            pickup_location_id=pickup_location.id,
            product_type=bidding_round.product_type,
            growing_period=bidding_round.growing_period,
            cache=ANY,
        )

    def test_get_withoutPickupLocation_returnsNull(self):
        create_open_round()
        self.client.force_login(MemberFactory.create())

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertIsNone(response.data["current_pickup_location"])

    def test_get_activeRound_returnsRoundAndProduct(self):
        create_open_round()

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual("active", response.data["round_status"])
        self.assertEqual(1, len(response.data["biddable_product"]["products"]))
        self.assertEqual(
            "90.00", response.data["biddable_product"]["products"][0]["reference_value"]
        )
        self.assertEqual("Gebot 1", response.data["texts"]["bid"]["level_1_label"])

    def test_get_includesProductImage(self):
        bidding_round = create_open_round()
        product = get_product_for_round(bidding_round)
        product.url_of_image_in_bestellwizard = "https://example.com/share.png"
        product.save(update_fields=["url_of_image_in_bestellwizard"])

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(
            "https://example.com/share.png",
            response.data["biddable_product"]["products"][0]["image_url"],
        )

    def test_get_withMember_returnsSepaAndBankingData(self):
        bidding_round = create_open_round()
        member = MemberFactory.create(
            account_owner="Test Owner", iban="DE89370400440532013000"
        )
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.QUARTERLY,
            valid_from=bidding_round.growing_period.start_date,
        )
        self.client.force_login(member)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTrue(response.data["sepa_enabled"])
        self.assertEqual("Test Owner", response.data["account_owner"])
        self.assertEqual("DE89370400440532013000", response.data["iban"])
        self.assertEqual("quarterly", response.data["payment_rhythm"])

    def test_get_withMember_returnsFirstName(self):
        create_open_round()
        member = MemberFactory.create(first_name="Jana")
        self.client.force_login(member)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual("Jana", response.data["first_name"])

    def test_get_anonymous_returnsNoFirstName(self):
        create_open_round()

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertIsNone(response.data["first_name"])

    def test_get_withActiveAssociationMembership_returnsNameAndPrice(self):
        bidding_round = create_open_round()
        membership_type = AssociationMembershipTypeFactory.create(name="Fördermitglied")
        AssociationMembershipTypePriceFactory.create(
            type=membership_type,
            valid_from=bidding_round.growing_period.start_date,
            price=Decimal("12.00"),
        )
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type=membership_type,
            start_date=bidding_round.growing_period.start_date,
            end_date=None,
        )
        self.client.force_login(member)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(
            {"name": "Fördermitglied", "price": "12.00"},
            response.data["association_membership"],
        )

    def test_get_membershipFeeWaivedWithProducts_returnsNull(self):
        bidding_round = create_open_round()
        membership_type = AssociationMembershipTypeFactory.create(name="Fördermitglied")
        AssociationMembershipTypePriceFactory.create(
            type=membership_type,
            valid_from=bidding_round.growing_period.start_date,
            price=Decimal("12.00"),
        )
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type=membership_type,
            start_date=bidding_round.growing_period.start_date,
            end_date=None,
        )
        self._set_parameter(
            ParameterKeys.ASSOCIATIONS_MEMBERSHIP_FEE_WAIVED_WITH_PRODUCTS, True
        )
        self.client.force_login(member)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertIsNone(response.data["association_membership"])

    def test_get_withoutActiveAssociationMembership_returnsNull(self):
        bidding_round = create_open_round()
        membership_type = AssociationMembershipTypeFactory.create()
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type=membership_type,
            start_date=bidding_round.growing_period.start_date
            - datetime.timedelta(days=100),
            end_date=bidding_round.growing_period.start_date
            - datetime.timedelta(days=1),
        )
        self.client.force_login(member)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertIsNone(response.data["association_membership"])

    def test_get_feedbackEnabledByDefault(self):
        create_open_round()

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTrue(response.data["feedback_enabled"])

    def test_get_feedbackDisabled_returnsFalse(self):
        create_open_round()
        self._set_parameter(ParameterKeys.BIDDING_ROUND_FEEDBACK_ENABLED, False)

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertFalse(response.data["feedback_enabled"])

    def test_get_productIntroEnabledByDefault(self):
        create_open_round()

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTrue(response.data["product_intro_enabled"])

    def test_get_productIntroDisabled_returnsFalse(self):
        create_open_round()
        self._set_parameter(
            ParameterKeys.BIDDING_ROUND_BID_PRODUCT_INTRO_ENABLED, False
        )

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertFalse(response.data["product_intro_enabled"])

    def test_get_textsContainPersonalizedSummaryTitleAndFinalSubmitLabel(self):
        create_open_round()

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(
            "{vorname}, hier nochmal dein Gebot auf einen Blick",
            response.data["texts"]["summary_title"],
        )
        self.assertEqual(
            "Gebot kostenpflichtig abgeben",
            response.data["texts"]["final_submit_label"],
        )

    def test_get_bidOptionsDefaultToOff(self):
        self._set_parameter(ParameterKeys.BIDDING_ROUND_BID_SHARES_ENABLED, False)
        self._set_parameter(ParameterKeys.BIDDING_ROUND_BID_CAROUSEL_ENABLED, False)
        create_open_round()

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertFalse(response.data["bid_options"]["quantity_enabled"])
        self.assertFalse(response.data["bid_options"]["carousel_enabled"])

    def test_get_bidOptionsEnabled_returnsTrue(self):
        create_open_round()

        response = self.client.get(reverse("bidding_rounds:public_data"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTrue(response.data["bid_options"]["quantity_enabled"])
        self.assertTrue(response.data["bid_options"]["carousel_enabled"])
