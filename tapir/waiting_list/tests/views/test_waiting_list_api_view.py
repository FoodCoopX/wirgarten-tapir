import datetime

from django.urls import reverse
from tapir.mail.services.shortcuts import make_timezone_aware

from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.configuration.models import TapirParameter
from tapir.core.config import LEGAL_STATUS_ASSOCIATION, LEGAL_STATUS_COOPERATIVE

from tapir.waiting_list.tests.factories import WaitingListEntryFactory
from tapir.wirgarten.models import (
    MemberPickupLocation,
    WaitingListProductWish,
    WaitingListPickupLocationWish,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    PickupLocationFactory,
    SubscriptionFactory,
    GrowingPeriodFactory,
    ProductCapacityFactory,
    PickupLocationCapabilityFactory,
    ProductPriceFactory,
    CoopShareTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestWaitingListAPIView(TapirIntegrationTest):
    maxDiff = 3000

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_waitingListView_loggedInAsNormalUser_redirectsToUserProfile(self):
        member = MemberFactory.create()
        self.client.force_login(member)

        response = self.client.get(reverse("waiting_list:api_list"))

        self.assertEqual(response.status_code, 403)

    def test_waitingListView_loggedInAsAdmin_returns200(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)

        url = reverse("waiting_list:api_list")
        url = f"{url}?limit=1&offset=0"
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)

    def test_waitingListView_default_returnsCorrectData(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)

        mock_timezone(self, datetime.datetime(year=2025, month=1, day=20))

        pickup_location = PickupLocationFactory.create()
        MemberPickupLocation.objects.create(
            pickup_location=pickup_location,
            member=member,
            valid_from=datetime.datetime(2025, 1, 1),
        )
        subscription = SubscriptionFactory.create(
            member=member,
            start_date=datetime.datetime(2025, 1, 1),
            end_date=datetime.datetime(2025, 12, 31),
        )

        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2025, month=1, day=1),
        )
        ProductCapacityFactory.create(
            product_type=subscription.product.type,
            period=growing_period,
            capacity=100,
        )
        ProductPriceFactory.create(product=subscription.product, size=1)
        PickupLocationCapabilityFactory.create(
            pickup_location=pickup_location,
            product_type=subscription.product.type,
            max_capacity=100,
        )

        entry_1 = WaitingListEntryFactory.create(member=member)
        entry_2 = WaitingListEntryFactory.create()
        entry_3 = WaitingListEntryFactory.create()

        # entries should be sorted by creation date
        entry_1.created_at = make_timezone_aware(
            datetime.datetime(year=2025, month=1, day=10)
        )
        entry_1.save()
        entry_2.created_at = make_timezone_aware(
            datetime.datetime(year=2025, month=1, day=15)
        )
        entry_2.save()
        entry_3.created_at = make_timezone_aware(
            datetime.datetime(year=2025, month=1, day=9)
        )
        entry_3.save()

        WaitingListProductWish.objects.create(
            waiting_list_entry=entry_1, product=subscription.product, quantity=7
        )
        WaitingListPickupLocationWish.objects.create(
            waiting_list_entry=entry_1, pickup_location=pickup_location, priority=5
        )

        url = reverse("waiting_list:api_list")
        url = f"{url}?limit=2&offset=0&order_by=created_at"
        response = self.client.get(url)

        response_content = response.json()
        self.assertEqual(3, response_content["count"])
        self.assertEqual(2, len(response_content["results"]))

        self.assertEqual(
            {
                "id": entry_3.id,
                "first_name": entry_3.first_name,
                "last_name": entry_3.last_name,
                "email": entry_3.email,
                "member_already_exists": False,
                "member_no": None,
                "number_of_coop_shares": entry_3.number_of_coop_shares,
                "payment_rhythm": None,
                "phone_number": str(entry_3.phone_number),
                "street": entry_3.street,
                "street_2": entry_3.street_2,
                "postcode": entry_3.postcode,
                "city": entry_3.city,
                "waiting_since": "2025-01-09T00:00:00+01:00",
                "pickup_location_wishes": [],
                "product_wishes": [],
                "category": entry_3.category,
                "comment": entry_3.comment,
                "current_pickup_location": None,
                "current_products": None,
                "date_of_entry_in_cooperative": None,
                "country": entry_3.country,
                "desired_start_date": None,
                "current_subscriptions": None,
                "url_to_member_profile": None,
                "link": None,
                "link_key": None,
                "link_sent_date": None,
                "birthdate": None,
                "account_owner": None,
                "iban": None,
                "can_be_fulfilled": False,
                "delivery_address": {
                    "same_as_billing_address": True,
                    "street": "",
                    "street_2": "",
                    "postcode": "",
                    "city": "",
                    "country": "DE",
                    "drop_off_location": "",
                },
            },
            response_content["results"][0],
        )

        self.assertEqual(entry_1.id, response_content["results"][1]["id"])
        self.assertTrue(response_content["results"][1]["member_already_exists"])
        self.assertEqual(
            member.first_name, response_content["results"][1]["first_name"]
        )
        self.assertEqual(
            pickup_location.id,
            response_content["results"][1]["current_pickup_location"]["id"],
        )
        self.assertEqual(
            subscription.product.id,
            response_content["results"][1]["current_products"][0]["id"],
        )
        self.assertEqual(
            subscription.product.id,
            response_content["results"][1]["product_wishes"][0]["product"]["id"],
        )
        self.assertEqual(
            7,
            response_content["results"][1]["product_wishes"][0]["quantity"],
        )
        self.assertEqual(
            5,
            response_content["results"][1]["pickup_location_wishes"][0]["priority"],
        )
        self.assertEqual(
            pickup_location.id,
            response_content["results"][1]["pickup_location_wishes"][0][
                "pickup_location"
            ]["id"],
        )
        self.assertEqual(
            subscription.id,
            response_content["results"][1]["current_subscriptions"][0]["id"],
        )
        self.assertEqual(
            subscription.id,
            response_content["results"][1]["current_subscriptions"][0]["id"],
        )
        url = reverse("wirgarten:member_detail", args=[member.id])
        self.assertEqual(
            url,
            response_content["results"][1]["url_to_member_profile"],
        )
        self.assertTrue(response_content["results"][1]["can_be_fulfilled"])

    def test_get_orderByMemberSinceAndLegalStatusIsCooperative_sortsByCoopEntryDate(
        self,
    ):
        self._set_legal_status(LEGAL_STATUS_COOPERATIVE)
        entry_early, entry_middle, entry_late = (
            self._create_entries_with_reversed_coop_and_association_dates(
                coop_entry_dates_are_ascending=True
            )
        )

        self.assertEqual(
            [entry_early.id, entry_middle.id, entry_late.id],
            self._get_ordered_entry_ids("member_since"),
        )
        self.assertEqual(
            [entry_late.id, entry_middle.id, entry_early.id],
            self._get_ordered_entry_ids("-member_since"),
        )

    def test_get_orderByMemberSinceAndLegalStatusIsAssociation_sortsByAssociationEntryDate(
        self,
    ):
        self._set_legal_status(LEGAL_STATUS_ASSOCIATION)
        entry_early, entry_middle, entry_late = (
            self._create_entries_with_reversed_coop_and_association_dates(
                coop_entry_dates_are_ascending=False
            )
        )

        self.assertEqual(
            [entry_early.id, entry_middle.id, entry_late.id],
            self._get_ordered_entry_ids("member_since"),
        )
        self.assertEqual(
            [entry_late.id, entry_middle.id, entry_early.id],
            self._get_ordered_entry_ids("-member_since"),
        )

    @staticmethod
    def _set_legal_status(legal_status: str):
        TapirParameter.objects.filter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS
        ).update(value=legal_status)

    @staticmethod
    def _create_entries_with_reversed_coop_and_association_dates(
        coop_entry_dates_are_ascending: bool,
    ):
        dates = [
            datetime.date(year=2022, month=3, day=1),
            datetime.date(year=2023, month=6, day=1),
            datetime.date(year=2024, month=9, day=1),
        ]
        entries = []
        for index, date in enumerate(dates):
            member = MemberFactory.create()
            other_date = dates[len(dates) - 1 - index]
            CoopShareTransactionFactory.create(
                member=member,
                valid_at=date if coop_entry_dates_are_ascending else other_date,
            )
            AssociationMembershipFactory.create(
                member=member,
                start_date=other_date if coop_entry_dates_are_ascending else date,
            )
            entries.append(WaitingListEntryFactory.create(member=member))
        return entries

    def _get_ordered_entry_ids(self, order_by: str):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        url = reverse("waiting_list:api_list")
        response = self.client.get(f"{url}?limit=10&offset=0&order_by={order_by}")
        self.assertEqual(200, response.status_code)
        return [entry["id"] for entry in response.json()["results"]]
