import datetime

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework import status

from tapir.configuration.models import TapirParameter
from tapir.wirgarten.models import PickupLocation, Subscription
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    NOW,
    TODAY,
    CoopShareTransactionFactory,
    GrowingPeriodFactory,
    MemberFactory,
    MemberPickupLocationFactory,
    PickupLocationFactory,
    ProductFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestSubscriptionListApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, NOW)
        self.growing_period = GrowingPeriodFactory.create()

    def _get(self, **params: str | int | bool):
        return self.client.get(
            reverse("subscriptions:subscription_list"),
            {"limit": 20, "offset": 0, **params},
        )

    def _get_result_ids(self, **params: str | int | bool) -> list[str]:
        response = self._get(**params)
        self.assertStatusCode(response, status.HTTP_200_OK)
        return [row["id"] for row in response.json()["results"]]

    def _create_subscription(self, **kwargs: object) -> Subscription:
        return SubscriptionFactory.create(period=self.growing_period, **kwargs)

    def test_get_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self._get()

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_default_returnsDisplayedDataOfTheContract(self):
        self._login_as_admin()
        member = MemberFactory.create(
            first_name="Erika", last_name="Mustermann", email="erika@example.com"
        )
        pickup_location = PickupLocationFactory.create(name="Hofladen")
        MemberPickupLocationFactory.create(
            member=member, pickup_location=pickup_location
        )
        product = ProductFactory.create(name="M", type__name="Ernteanteile")
        subscription = self._create_subscription(
            member=member, product=product, quantity=2, price_override=42.5
        )

        response = self._get()

        self.assertStatusCode(response, status.HTTP_200_OK)
        row = response.json()["results"][0]
        self.assertEqual(subscription.id, row["id"])
        self.assertEqual(member.id, row["member_id"])
        self.assertEqual("Erika Mustermann", row["member_name"])
        self.assertEqual("erika@example.com", row["member_email"])
        self.assertEqual("Ernteanteile", row["product_type_name"])
        self.assertEqual("M", row["product_name"])
        self.assertEqual(2, row["quantity"])
        self.assertEqual(42.5, row["monthly_price"])
        self.assertTrue(row["price_overridden"])
        self.assertEqual("Hofladen", row["pickup_location_name"])

    def test_get_memberHasOnlyAFuturePickupLocation_showsThatPickupLocation(self):
        self._login_as_admin()
        member = MemberFactory.create()
        MemberPickupLocationFactory.create(
            member=member,
            pickup_location=PickupLocationFactory.create(name="Hofladen"),
            valid_from=TODAY + datetime.timedelta(days=10),
        )
        self._create_subscription(member=member)

        response = self._get()

        self.assertEqual(
            "Hofladen", response.json()["results"][0]["pickup_location_name"]
        )

    def test_get_moreContractsThanTheLimit_countAndQuantitySumCoverAllContracts(
        self,
    ):
        self._login_as_admin()
        for quantity in [1, 2, 4]:
            self._create_subscription(quantity=quantity)

        response = self._get(limit=2)

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(3, response.json()["count"])
        self.assertEqual(7, response.json()["quantity_sum"])
        self.assertEqual(2, len(response.json()["results"]))

    def test_get_memberContractsSplitAcrossPages_eachContractListedOnceInStableOrder(
        self,
    ):
        self._login_as_admin()
        member = MemberFactory.create()
        subscription_ids = {
            self._create_subscription(member=member).id for _ in range(5)
        }

        ids_in_one_page = self._get_result_ids(o="member__first_name", limit=5)
        ids_across_pages = [
            subscription_id
            for offset in [0, 2, 4]
            for subscription_id in self._get_result_ids(
                o="member__first_name", limit=2, offset=offset
            )
        ]

        self.assertEqual(subscription_ids, set(ids_in_one_page))
        self.assertEqual(ids_in_one_page, ids_across_pages)

    def test_get_noPeriodGiven_returnsOnlyContractsOfTheCurrentPeriod(self):
        self._login_as_admin()
        current_subscription = self._create_subscription()
        SubscriptionFactory.create(
            period=GrowingPeriodFactory.create(
                start_date=self.growing_period.end_date + datetime.timedelta(days=1)
            )
        )

        self.assertEqual([current_subscription.id], self._get_result_ids())

    def test_get_searchByName_returnsContractsOfAllMatchingMembers(self):
        self._login_as_admin()
        anna_subscription = self._create_subscription(
            member=MemberFactory.create(first_name="Anna", last_name="Müller")
        )
        other_anna_subscription = self._create_subscription(
            member=MemberFactory.create(first_name="Anna", last_name="Schmidt")
        )
        self._create_subscription(
            member=MemberFactory.create(first_name="Erika", last_name="Müller")
        )

        self.assertEqual(
            {anna_subscription.id, other_anna_subscription.id},
            set(self._get_result_ids(search="anna")),
        )
        self.assertEqual(
            [anna_subscription.id], self._get_result_ids(search="müller anna")
        )

    def test_get_searchByMemberNumber_returnsContractsOfThatMember(self):
        self._login_as_admin()
        subscription = self._create_subscription(
            member=MemberFactory.create(member_no=4711)
        )
        self._create_subscription(member=MemberFactory.create(member_no=815))

        self.assertEqual([subscription.id], self._get_result_ids(search="4711"))

    def test_get_unknownMemberId_noContractsAndNoMemberSummary(self):
        self._login_as_admin()
        self._create_subscription()

        response = self._get(member="unknown")

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual([], response.json()["results"])
        self.assertIsNone(response.json()["filtered_member"])

    def test_get_filteredByMember_returnsOnlyContractsOfThatMemberAndTheMemberSummary(
        self,
    ):
        self._login_as_admin()
        member = MemberFactory.create(first_name="Erika", last_name="Mustermann")
        subscription = self._create_subscription(member=member)
        self._create_subscription()

        response = self._get(member=member.id)

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(
            [subscription.id], [row["id"] for row in response.json()["results"]]
        )
        self.assertEqual(member.id, response.json()["filtered_member"]["id"])
        self.assertEqual(
            "Erika Mustermann", response.json()["filtered_member"]["display_name"]
        )

    def test_get_notFilteredByMember_noMemberSummary(self):
        self._login_as_admin()

        response = self._get()

        self.assertIsNone(response.json()["filtered_member"])

    def test_get_filteredByPickupLocation_returnsOnlyContractsOfMembersAtThatPickupLocation(
        self,
    ):
        self._login_as_admin()
        pickup_location = PickupLocationFactory.create()
        member_at_pickup_location = MemberFactory.create()
        MemberPickupLocationFactory.create(
            member=member_at_pickup_location, pickup_location=pickup_location
        )
        subscription = self._create_subscription(member=member_at_pickup_location)
        other_member = MemberFactory.create()
        MemberPickupLocationFactory.create(member=other_member)
        self._create_subscription(member=other_member)

        self.assertEqual(
            [subscription.id],
            self._get_result_ids(pickup_location=pickup_location.id),
        )

    def test_get_filteredByProductTypeAndProduct_returnsOnlyMatchingContracts(self):
        self._login_as_admin()
        product = ProductFactory.create()
        other_product_same_type = ProductFactory.create(type=product.type)
        subscription = self._create_subscription(product=product)
        subscription_same_type = self._create_subscription(
            product=other_product_same_type
        )
        self._create_subscription()

        self.assertEqual(
            {subscription.id, subscription_same_type.id},
            set(self._get_result_ids(product__type=product.type.id)),
        )
        self.assertEqual([subscription.id], self._get_result_ids(product=product.id))

    def test_get_filteredByMembershipType_returnsOnlyContractsOfMatchingMembers(
        self,
    ):
        self._login_as_admin()
        coop_member = MemberFactory.create()
        CoopShareTransactionFactory.create(member=coop_member)
        coop_member_subscription = self._create_subscription(member=coop_member)
        student_subscription = self._create_subscription(
            member=MemberFactory.create(is_student=True)
        )

        self.assertEqual(
            [coop_member_subscription.id],
            self._get_result_ids(membership_type="mitglied"),
        )
        self.assertEqual(
            [student_subscription.id],
            self._get_result_ids(membership_type="student"),
        )

    def test_get_unknownMembershipType_returns400(self):
        self._login_as_admin()

        response = self._get(membership_type="unknown")

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)

    def test_get_endedContracts_shownOnlyWhenRequested(self):
        self._login_as_admin()
        running_subscription = self._create_subscription()
        ended_subscription = self._create_subscription(
            end_date=TODAY - datetime.timedelta(days=1)
        )

        self.assertEqual([running_subscription.id], self._get_result_ids())
        self.assertEqual(
            [ended_subscription.id],
            self._get_result_ids(show_only_ended_contracts=True),
        )

    def test_get_showOnlyPriceOverrideZero_returnsOnlyContractsExemptFromPayment(
        self,
    ):
        self._login_as_admin()
        exempt_subscription = self._create_subscription(price_override=0)
        self._create_subscription(price_override=10)
        self._create_subscription()

        self.assertEqual(
            [exempt_subscription.id],
            self._get_result_ids(show_only_price_override_zero=True),
        )

    def test_get_showOnlyManualTrialPeriod_returnsOnlyContractsWithManuallyChangedTrialPeriod(
        self,
    ):
        self._login_as_admin()
        trial_disabled_subscription = self._create_subscription(trial_disabled=True)
        trial_overridden_subscription = self._create_subscription(
            trial_end_date_override=TODAY + datetime.timedelta(days=5)
        )
        self._create_subscription()

        self.assertEqual(
            {trial_disabled_subscription.id, trial_overridden_subscription.id},
            set(self._get_result_ids(show_only_manual_trial_period=True)),
        )

    def test_get_trialPeriodEnabled_trialEndDateOnlyForContractsInTrial(self):
        self._login_as_admin()
        TapirParameter.objects.filter(key=ParameterKeys.TRIAL_PERIOD_ENABLED).update(
            value=True
        )
        trial_end_date = TODAY + datetime.timedelta(days=5)
        subscription_in_trial = self._create_subscription(
            trial_end_date_override=trial_end_date
        )
        subscription_after_trial = self._create_subscription(
            trial_end_date_override=TODAY - datetime.timedelta(days=5)
        )

        response = self._get()

        self.assertStatusCode(response, status.HTTP_200_OK)
        trial_end_dates = {
            row["id"]: row["trial_end_date"] for row in response.json()["results"]
        }
        self.assertEqual(
            {
                subscription_in_trial.id: trial_end_date.isoformat(),
                subscription_after_trial.id: None,
            },
            trial_end_dates,
        )
        self.assertEqual(
            [subscription_in_trial.id],
            self._get_result_ids(show_only_trial_period=True),
        )

    def test_get_moreContracts_sameNumberOfQueries(self):
        self._login_as_admin()
        pickup_location = PickupLocationFactory.create()
        self._create_coop_member_subscription(pickup_location=pickup_location)
        with CaptureQueriesContext(connection) as queries_for_one_contract:
            self._get()

        for _ in range(2):
            self._create_coop_member_subscription(pickup_location=pickup_location)
        with CaptureQueriesContext(connection) as queries_for_three_contracts:
            response = self._get()

        self.assertEqual(3, len(response.json()["results"]))
        self.assertEqual(
            len(queries_for_one_contract), len(queries_for_three_contracts)
        )

    def _create_coop_member_subscription(self, pickup_location: PickupLocation):
        member = MemberFactory.create()
        CoopShareTransactionFactory.create(member=member)
        MemberPickupLocationFactory.create(
            member=member, pickup_location=pickup_location
        )
        self._create_subscription(member=member)
