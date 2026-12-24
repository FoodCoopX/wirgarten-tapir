import datetime
import json

from rest_framework import status
from rest_framework.reverse import reverse

from tapir.configuration.models import TapirParameter
from tapir.configuration.parameter import get_parameter_value
from tapir.deliveries.config import (
    DELIVERY_DONATION_MODE_DISABLED,
    DELIVERY_DONATION_MODE_ALWAYS_POSSIBLE,
)
from tapir.deliveries.models import Joker
from tapir.deliveries.tests.factories import DeliveryDonationFactory, JokerFactory
from tapir.wirgarten.models import PickupLocationOpeningTime
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests import factories
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    GrowingPeriodFactory,
    MemberPickupLocationFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestGetMemberJokerInformationView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        TapirParameter.objects.filter(key=ParameterKeys.DELIVERY_DONATION_MODE).update(
            value=DELIVERY_DONATION_MODE_ALWAYS_POSSIBLE
        )

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(self, factories.NOW)

    def test_getMemberJokerInformationView_accessOtherMemberInfoAsNormalUser_returns403(
        self,
    ):
        user = MemberFactory.create()
        other_member = MemberFactory.create()
        GrowingPeriodFactory.create()

        self.client.force_login(user)

        response = self.client.get(
            reverse("deliveries:member_joker_information")
            + "?member_id="
            + other_member.id
        )

        self.assertEqual(status.HTTP_403_FORBIDDEN, response.status_code)

    def test_getMemberJokerInformationView_accessOtherMemberInfoAsAdmin_returnsStatus200(
        self,
    ):
        user = MemberFactory.create(is_superuser=True)
        other_member = MemberFactory.create()
        GrowingPeriodFactory.create()
        self.client.force_login(user)

        response = self.client.get(
            reverse("deliveries:member_joker_information")
            + "?member_id="
            + other_member.id
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)

    def test_getMemberJokerInformationView_accessOwnInfoAsNormalMember_returnsCorrectJokerInformation(
        self,
    ):
        user = MemberFactory.create(is_superuser=False)
        self.client.force_login(user)
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2023, month=1, day=1),
            end_date=datetime.date(year=2023, month=12, day=31),
            max_jokers_per_member=3,
            joker_restrictions="01.08.-31.08.[2]",
        )
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2024, month=1, day=1),
            end_date=datetime.date(year=2024, month=12, day=31),
            max_jokers_per_member=2,
            joker_restrictions="disabled",
        )
        Joker.objects.create(
            member=user, date=datetime.date(year=2023, month=7, day=15)
        )

        response = self.client.get(
            reverse("deliveries:member_joker_information") + "?member_id=" + user.id
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        response_content = json.loads(response.content)
        self.assertEqual(1, len(response_content["used_jokers"]))
        self.assertEqual(
            "2023-07-15", response_content["used_jokers"][0]["joker"]["date"]
        )
        self.assertEqual(
            get_parameter_value(ParameterKeys.MEMBER_PICKUP_LOCATION_CHANGE_UNTIL),
            response_content["weekday_limit"],
        )
        self.assertEqual(len(response_content["used_joker_in_growing_period"]), 2)
        self.assertEqual(
            [
                {
                    "growing_period_end": "2023-12-31",
                    "growing_period_start": "2023-01-01",
                    "joker_restrictions": [
                        {
                            "end_day": 31,
                            "end_month": 8,
                            "max_jokers": 2,
                            "start_day": 1,
                            "start_month": 8,
                        }
                    ],
                    "max_jokers": 3,
                    "number_of_used_jokers": 1,
                },
                {
                    "growing_period_end": "2024-12-31",
                    "growing_period_start": "2024-01-01",
                    "joker_restrictions": [],
                    "max_jokers": 2,
                    "number_of_used_jokers": 0,
                },
            ],
            response_content["used_joker_in_growing_period"],
        )

    def test_getMemberJokerInformationView_default_doesntReturnJokersOfPastPeriod(
        self,
    ):
        user = MemberFactory.create(is_superuser=False)
        self.client.force_login(user)
        GrowingPeriodFactory.create(end_date=factories.NOW - datetime.timedelta(days=1))
        Joker.objects.create(  # joker in past period
            member=user, date=factories.NOW - datetime.timedelta(days=2)
        )
        GrowingPeriodFactory.create(
            start_date=factories.NOW.date(),
            end_date=factories.NOW.date() + datetime.timedelta(days=20),
        )
        Joker.objects.create(  # joker in current period
            member=user, date=datetime.date(year=2023, month=7, day=15)
        )

        response = self.client.get(
            reverse("deliveries:member_joker_information") + "?member_id=" + user.id
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        response_content = json.loads(response.content)
        self.assertEqual(1, len(response_content["used_jokers"]))
        self.assertEqual(
            "2023-07-15", response_content["used_jokers"][0]["joker"]["date"]
        )

    def test_getMemberJokerInformationView_accessOwnInfoAsNormalMember_returnsCorrectDonationInformation(
        self,
    ):
        user = MemberFactory.create(is_superuser=False)
        self.client.force_login(user)
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2023, month=1, day=1),
            end_date=datetime.date(year=2023, month=12, day=31),
        )
        DeliveryDonationFactory.create(
            member=user, date=datetime.date(year=2022, month=12, day=31)
        )
        DeliveryDonationFactory.create(
            member=user, date=datetime.date(year=2023, month=7, day=17)
        )
        DeliveryDonationFactory.create(
            member=user, date=datetime.date(year=2023, month=8, day=18)
        )

        response = self.client.get(
            reverse("deliveries:member_joker_information") + "?member_id=" + user.id
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        response_content = json.loads(response.content)

        self.assertEqual(2, len(response_content["used_donations"]))
        self.assertEqual(
            "2023-07-17", response_content["used_donations"][0]["donation"]["date"]
        )
        self.assertEqual(
            "2023-08-18", response_content["used_donations"][1]["donation"]["date"]
        )

    def test_getMemberJokerInformationView_bothJokerAndDonationFeatureDisabled_returns403(
        self,
    ):
        TapirParameter.objects.filter(key=ParameterKeys.JOKERS_ENABLED).update(
            value=False
        )
        TapirParameter.objects.filter(key=ParameterKeys.DELIVERY_DONATION_MODE).update(
            value=DELIVERY_DONATION_MODE_DISABLED
        )
        GrowingPeriodFactory.create()

        user = MemberFactory.create(is_superuser=True)
        other_member = MemberFactory.create()
        self.client.force_login(user)

        response = self.client.get(
            reverse("deliveries:member_joker_information")
            + "?member_id="
            + other_member.id
        )

        self.assertEqual(status.HTTP_403_FORBIDDEN, response.status_code)

    def test_getMemberJokerInformationView_adjustedDeliveryDayIsNotTheSameAsGeneralDeliveryDay_returnsCorrectDeliveryDay(
        self,
    ):
        # regression test for infra#230 https://github.com/FoodCoopX/infra/issues/230

        user = MemberFactory.create(is_superuser=False)
        self.client.force_login(user)
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2023, month=1, day=1),
            end_date=datetime.date(year=2023, month=12, day=31),
        )
        JokerFactory.create(member=user, date=datetime.date(year=2023, month=7, day=15))
        DeliveryDonationFactory.create(
            member=user, date=datetime.date(year=2023, month=7, day=17)
        )
        member_pickup_location = MemberPickupLocationFactory.create(
            valid_from=datetime.date(year=2023, month=1, day=1), member=user
        )
        PickupLocationOpeningTime.objects.create(
            pickup_location=member_pickup_location.pickup_location,
            day_of_week=3,
            open_time=datetime.time(hour=8),
            close_time=datetime.time(hour=9),
        )
        self._set_parameter(key=ParameterKeys.DELIVERY_DAY, value=2)

        response = self.client.get(
            reverse("deliveries:member_joker_information") + "?member_id=" + user.id
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        response_content = json.loads(response.content)
        self.assertEqual(1, len(response_content["used_jokers"]))
        self.assertEqual(
            "2023-07-13", response_content["used_jokers"][0]["delivery_date"]
        )
        self.assertEqual(1, len(response_content["used_donations"]))
        self.assertEqual(
            "2023-07-20", response_content["used_donations"][0]["delivery_date"]
        )

    def test_getMemberJokerInformationView_noOwnExplanationText_returnsEmptyTextAndExplanationSettings(
        self,
    ):
        user = MemberFactory.create(is_superuser=False)
        self.client.force_login(user)
        GrowingPeriodFactory.create()

        response = self.client.get(
            reverse("deliveries:member_joker_information") + "?member_id=" + user.id
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        response_content = json.loads(response.content)
        self.assertEqual("", response_content["explanation_text"])
        self.assertEqual(
            {
                "joker_credits_enabled": True,
                "donations_only_after_jokers": False,
                "limited_to_product_types": [],
            },
            response_content["explanation_settings"],
        )
